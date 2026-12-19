import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounting import services as ledger
from accounting.chart import RECEIVABLE, ensure_chart
from fees.models import Invoice, InvoiceLine
from students.models import Term

from .models import Book, LibrarySettings, Loan, Reservation

MANAGE = ("ADMIN", "HEADMASTER")
FINE_INCOME = "4090"


def settings_for():
    s, _ = LibrarySettings.objects.get_or_create()
    return s


def can_manage(user):
    if user.role not in MANAGE:
        raise PermissionDenied("Only the head teacher or admin runs the library desk.")


def borrower_kwargs(student=None, user=None):
    if (student is None) == (user is None):
        raise ValidationError({"borrower": "Choose one borrower: a student or a staff member."})
    return {"borrower_student": student} if student else {"borrower_user": user}


def same_borrower(obj, kw):
    if "borrower_student" in kw:
        return obj.borrower_student_id == kw["borrower_student"].id
    return obj.borrower_user_id == kw["borrower_user"].id


def active_loans_count(kw):
    return Loan.objects.filter(returned_on__isnull=True, **kw).count()


def free_copies(book, exclude_for=None):
    """Copies on the shelf: total, minus what is out, minus copies held for people who have been told one is ready."""
    out = Loan.objects.filter(book=book, returned_on__isnull=True).count()
    held = Reservation.objects.filter(book=book, status="READY").exclude(
        **({} if exclude_for is None else _res_match(exclude_for))).count()
    return book.copies - out - held


def _res_match(kw):
    return {"borrower_student": kw["borrower_student"]} if "borrower_student" in kw else {"borrower_user": kw["borrower_user"]}


def issue(book, user, student=None, staff=None):
    can_manage(user)
    if not book.active:
        raise ValidationError({"book": "This book has been withdrawn from the library."})
    kw = borrower_kwargs(student, staff)
    st = settings_for()
    if active_loans_count(kw) >= st.max_loans:
        raise ValidationError({"borrower": f"This borrower already has {st.max_loans} books out. Return one first."})
    if Loan.objects.filter(book=book, returned_on__isnull=True, **kw).exists():
        raise ValidationError({"book": "This borrower already has this book."})
    my_ready = Reservation.objects.filter(book=book, status="READY", **kw).first()
    if my_ready is None and free_copies(book) <= 0:
        raise ValidationError({"book": "No copy is free. The borrower can reserve it and will be told when one returns."})
    today = timezone.localdate()
    with transaction.atomic():
        loan = Loan.objects.create(book=book, issued_on=today, due_on=today + datetime.timedelta(days=st.loan_days), issued_by_id=user.id, **kw)
        if my_ready:
            my_ready.status = "FULFILLED"
            my_ready.save()
    return loan


def _post_fine(loan):
    """Adds the fine to the student's current invoice and posts it to the books. No invoice yet: it waits, and shows as outstanding."""
    if loan.borrower_student_id is None:
        loan.fine_status = "OUTSTANDING"
        return
    term = Term.objects.filter(is_current=True).first()
    inv = Invoice.objects.filter(student_id=loan.borrower_student_id, term=term).first() if term else None
    if inv is None:
        loan.fine_status = "OUTSTANDING"
        return
    ensure_chart()
    with transaction.atomic():
        InvoiceLine.objects.create(invoice=inv, description=f"Library fine: {loan.book.title}", amount=loan.fine_amount,
                                   account_code=FINE_INCOME, kind="OPTIONAL")
        inv.total = sum((l.amount for l in InvoiceLine.objects.filter(invoice=inv)), Decimal("0"))
        inv.save(update_fields=["total"])
        ledger.post("INVOICE", f"LIBFINE:{loan.id}", timezone.localdate(), f"Library fine {inv.number}",
                    [(RECEIVABLE, loan.fine_amount, 0, "Library fine"), (FINE_INCOME, 0, loan.fine_amount, "Library fine")])
    loan.fine_status = "POSTED"


def give_back(loan, user):
    can_manage(user)
    if loan.returned_on:
        raise ValidationError({"detail": "This book has already been returned."})
    today = timezone.localdate()
    st = settings_for()
    overdue = max(0, (today - loan.due_on).days)
    fine = min(Decimal(overdue) * st.fine_per_day, st.max_fine).quantize(Decimal("0.01"))
    with transaction.atomic():
        loan.returned_on = today
        loan.fine_amount = fine
        loan.fine_status = "NONE"
        if fine > 0:
            _post_fine(loan)
        loan.save()
        nxt = Reservation.objects.filter(book=loan.book, status="WAITING").order_by("created_at").first()
        if nxt:
            nxt.status, nxt.ready_on = "READY", today
            nxt.save()
    return loan


def reserve(book, user, student=None, staff=None):
    can_manage(user)
    kw = borrower_kwargs(student, staff)
    if Reservation.objects.filter(book=book, status__in=["WAITING", "READY"], **kw).exists():
        raise ValidationError({"book": "This borrower already has a reservation for this book."})
    if free_copies(book) > 0:
        raise ValidationError({"book": "A copy is on the shelf now. Issue it instead of reserving."})
    return Reservation.objects.create(book=book, **kw)
