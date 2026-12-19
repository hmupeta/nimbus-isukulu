from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from portal.views import children_of
from students.models import Student
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Book, LibrarySettings, Loan, Reservation

ALL_STAFF = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")


def book_dict(b):
    return {"id": str(b.id), "title": b.title, "author": b.author, "isbn": b.isbn, "category": b.category,
            "copies": b.copies, "onShelf": service.free_copies(b), "active": b.active}


def loan_dict(l):
    return {"id": str(l.id), "bookId": str(l.book_id), "book": l.book.title, "borrower": (f"{l.borrower_student.first_name} {l.borrower_student.last_name}" if l.borrower_student_id else l.borrower_user.full_name),
            "issuedOn": l.issued_on, "dueOn": l.due_on, "returnedOn": l.returned_on,
            "overdue": bool(l.returned_on is None and l.due_on < __import__("django.utils.timezone", fromlist=["localdate"]).localdate()),
            "fine": float(l.fine_amount), "fineStatus": l.fine_status}


def res_dict(r):
    return {"id": str(r.id), "bookId": str(r.book_id), "book": r.book.title,
            "borrower": (f"{r.borrower_student.first_name} {r.borrower_student.last_name}" if r.borrower_student_id else r.borrower_user.full_name),
            "status": r.status, "readyOn": r.ready_on}


class BooksView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def get(self, request):
        qs = Book.objects.order_by("title")
        if get_param(request, "q"):
            q = get_param(request, "q")
            from django.db.models import Q
            qs = qs.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(isbn__icontains=q))
        return Response([book_dict(b) for b in qs[:300]])

    def post(self, request):
        service.can_manage(request.user)
        d = request.data
        title = str(d.get("title") or "").strip()
        if not title:
            raise ValidationError({"title": "Give the book a title."})
        copies = int(d.get("copies") or 1)
        if copies < 1:
            raise ValidationError({"copies": "A book needs at least one copy."})
        b = Book.objects.create(title=title[:200], author=str(d.get("author") or "")[:150], isbn=str(d.get("isbn") or "")[:20],
                                category=str(d.get("category") or "")[:80], copies=copies)
        return Response(book_dict(b), status=201)


class LoansView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def get(self, request):
        qs = Loan.objects.select_related("book", "borrower_student", "borrower_user").order_by("-issued_on")
        if get_param(request, "open") == "1":
            qs = qs.filter(returned_on__isnull=True)
        return Response([loan_dict(l) for l in qs[:300]])

    def post(self, request):
        d = request.data
        book = Book.objects.filter(id=parse_uuid(d.get("book_id"), "bookId")).first()
        if book is None:
            raise NotFound("Book not found.")
        st = Student.objects.filter(id=parse_uuid(d["student_id"], "studentId")).first() if d.get("student_id") else None
        from accounts.models import User
        staff = User.objects.filter(id=parse_uuid(d["user_id"], "userId")).first() if d.get("user_id") else None
        loan = service.issue(book, request.user, student=st, staff=staff)
        return Response(loan_dict(loan), status=201)


class ReturnView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def post(self, request, pk):
        loan = Loan.objects.select_related("book", "borrower_student", "borrower_user").filter(id=pk).first()
        if loan is None:
            raise NotFound()
        service.give_back(loan, request.user)
        return Response(loan_dict(Loan.objects.select_related("book", "borrower_student", "borrower_user").get(id=loan.id)))


class ReservationsView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def get(self, request):
        return Response([res_dict(r) for r in Reservation.objects.select_related("book", "borrower_student", "borrower_user")
                         .exclude(status__in=["FULFILLED", "CANCELLED"]).order_by("book__title", "created_at")])

    def post(self, request):
        d = request.data
        book = Book.objects.filter(id=parse_uuid(d.get("book_id"), "bookId")).first()
        if book is None:
            raise NotFound("Book not found.")
        st = Student.objects.filter(id=parse_uuid(d["student_id"], "studentId")).first() if d.get("student_id") else None
        from accounts.models import User
        staff = User.objects.filter(id=parse_uuid(d["user_id"], "userId")).first() if d.get("user_id") else None
        r = service.reserve(book, request.user, student=st, staff=staff)
        return Response(res_dict(r), status=201)


class CancelReservationView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def post(self, request, pk):
        service.can_manage(request.user)
        r = Reservation.objects.select_related("book", "borrower_student", "borrower_user").filter(id=pk).first()
        if r is None:
            raise NotFound()
        r.status = "CANCELLED"
        r.save()
        return Response(res_dict(r))


class SettingsView(APIView):
    permission_classes = [only(*ALL_STAFF)]

    def get(self, request):
        s = service.settings_for()
        return Response({"loanDays": s.loan_days, "finePerDay": float(s.fine_per_day), "maxFine": float(s.max_fine), "maxLoans": s.max_loans})

    def put(self, request):
        service.can_manage(request.user)
        s = service.settings_for()
        d = request.data
        s.loan_days = int(d.get("loan_days", s.loan_days))
        s.fine_per_day = d.get("fine_per_day", s.fine_per_day)
        s.max_fine = d.get("max_fine", s.max_fine)
        s.max_loans = int(d.get("max_loans", s.max_loans))
        s.save()
        return Response({"loanDays": s.loan_days, "finePerDay": float(s.fine_per_day), "maxFine": float(s.max_fine), "maxLoans": s.max_loans})


class ChildLibraryView(APIView):
    """Parents see the books their child has out, due dates, and any fine."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        loans = Loan.objects.filter(borrower_student=child).select_related("book", "borrower_student").order_by("-issued_on")
        return Response({"out": [loan_dict(l) for l in loans if l.returned_on is None],
                         "history": [loan_dict(l) for l in loans if l.returned_on is not None][:20],
                         "fines": float(sum((l.fine_amount for l in loans if l.fine_status != "NONE"), 0))})
