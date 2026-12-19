import datetime
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import OFFICE, only, role_permission
from students.models import Student, Term
from tenancy.viewsets import TenantModelViewSet, get_param, parse_uuid

from .models import FeeItem, Invoice, InvoiceLine, Payment
from .serializers import FeeItemSerializer
from accounting.services import post_invoice
from notifications.service import queue_invoice_issued, queue_payment_received, school_currency

from .services import ZERO, annotate_paid, filter_status, finance_summary, status_of

FINANCE_ROLES = ("ADMIN", "FINANCE")


class FeeItemViewSet(TenantModelViewSet):
    model = FeeItem
    serializer_class = FeeItemSerializer
    permission_classes = [role_permission(OFFICE, FINANCE_ROLES)]
    search_fields = ("name",)

    def base_queryset(self):
        qs = FeeItem.objects.select_related("term", "grade_level").order_by("-term__start_date", "name")
        term_id = self.request.query_params.get("termId")
        if term_id:
            qs = qs.filter(term_id=parse_uuid(term_id, "termId"))
        kind = self.request.query_params.get("kind")
        if kind in ("MANDATORY", "OPTIONAL"):
            qs = qs.filter(kind=kind)
        return qs


def invoice_dict(inv, paid=None, detail=False, include_void=True):
    payments = list(inv.payments.order_by("created_at")) if detail or paid is None else []
    if paid is None:
        paid = sum((p.amount for p in payments if not p.is_void), ZERO)
    st = inv.student
    d = {"id": str(inv.id), "number": inv.number, "student_id": str(st.id),
         "student_name": f"{st.first_name} {st.last_name}", "admission_no": st.admission_no,
         "class_name": st.school_class.name if st.school_class_id else None,
         "term_id": str(inv.term_id), "term_name": inv.term.name,
         "total": float(inv.total), "paid": float(paid), "balance": float(inv.total - paid),
         "status": status_of(inv.total, paid), "issued_on": inv.issued_on, "due_date": inv.due_date}
    if detail:
        d["lines"] = [{"id": str(l.id), "description": l.description, "amount": float(l.amount), "kind": l.kind} for l in inv.lines.all()]
        d["mandatoryTotal"] = float(sum((l.amount for l in inv.lines.all() if l.kind == "MANDATORY"), ZERO))
        d["optionalTotal"] = float(sum((l.amount for l in inv.lines.all() if l.kind == "OPTIONAL"), ZERO))
        d["payments"] = [{"id": str(p.id), "amount": float(p.amount), "method": p.method, "reference": p.reference,
                          "received_on": p.received_on, "is_void": p.is_void, "void_reason": p.void_reason}
                         for p in payments if include_void or not p.is_void]
    return d


def parse_date(v, field):
    if v in (None, ""):
        return None
    try:
        return datetime.date.fromisoformat(str(v))
    except ValueError:
        raise ValidationError({field: "Use the format YYYY-MM-DD."})


def current_term_or_param(request):
    tid = get_param(request, "term_id")
    if tid:
        t = Term.objects.filter(id=parse_uuid(tid, "termId")).first()
        if t is None:
            raise NotFound("Term not found.")
        return t
    return Term.objects.filter(is_current=True).first() or Term.objects.order_by("-start_date").first()


class InvoiceListView(APIView):
    permission_classes = [role_permission(OFFICE, OFFICE)]

    def get(self, request):
        qs = annotate_paid(Invoice.objects.select_related("student__school_class", "term"))
        term_id = get_param(request, "term_id")
        if term_id:
            qs = qs.filter(term_id=parse_uuid(term_id, "termId"))
        class_id = get_param(request, "class_id")
        if class_id:
            qs = qs.filter(student__school_class_id=parse_uuid(class_id, "classId"))
        qs = filter_status(qs, request.query_params.get("status", ""))
        s = request.query_params.get("search", "").strip()
        if s:
            qs = qs.filter(Q(student__first_name__icontains=s) | Q(student__last_name__icontains=s)
                           | Q(student__admission_no__icontains=s) | Q(number__icontains=s))
        return Response([invoice_dict(i, paid=i.paid) for i in qs.order_by("-issued_on", "-number")])


class InvoiceDetailView(APIView):
    permission_classes = [role_permission(OFFICE, OFFICE)]

    def get(self, request, pk):
        inv = Invoice.objects.select_related("student__school_class", "term").filter(id=pk).first()
        if inv is None:
            raise NotFound()
        return Response(invoice_dict(inv, detail=True))


class GenerateInvoicesView(APIView):
    permission_classes = [only(*FINANCE_ROLES)]

    def post(self, request):
        term = Term.objects.filter(id=parse_uuid(request.data.get("term_id"), "termId")).first()
        if term is None:
            raise NotFound("Term not found.")
        gl = request.data.get("grade_level_id")
        due = parse_date(request.data.get("due_date"), "dueDate")
        items = list(FeeItem.objects.filter(term=term))
        if not items:
            raise ValidationError({"detail": f"Add fee items for {term.name} first."})
        students = Student.objects.filter(status="ACTIVE", school_class__isnull=False).select_related("school_class") \
            .order_by("school_class__name", "last_name", "first_name")
        if gl:
            students = students.filter(school_class__grade_level_id=parse_uuid(gl, "gradeLevelId"))
        existing = set(Invoice.objects.filter(term=term).values_list("student_id", flat=True))
        created = skipped = no_items = 0
        currency = school_currency()
        try:
            with transaction.atomic():
                seq = Invoice.objects.count()
                for st in students:
                    if st.id in existing:
                        skipped += 1
                        continue
                    # mandatory fees go to everyone; optional fees only to students who opted in
                    from .optional import opted_item_ids
                    opted = opted_item_ids(st, term)
                    applicable = [i for i in items if (i.grade_level_id is None or i.grade_level_id == st.school_class.grade_level_id)
                                  and (i.kind == "MANDATORY" or str(i.id) in opted)]
                    if not applicable:
                        no_items += 1
                        continue
                    seq += 1
                    inv = Invoice.objects.create(student=st, term=term, number=f"INV-{term.start_date.year}-{seq:05d}",
                                                 total=sum((i.amount for i in applicable), ZERO), due_date=due,
                                                 created_by_id=request.user.id)
                    for i in applicable:
                        InvoiceLine.objects.create(invoice=inv, description=i.name, amount=i.amount, account_code=i.income_code, kind=i.kind)
                    post_invoice(inv)  # the ledger records the bill as it is issued
                    from accommodation.service import charge_for_invoice
                    charge_for_invoice(inv)  # bed fees for boarders join the term invoice
                    queue_invoice_issued(inv, currency)
                    created += 1
        except IntegrityError:
            return Response({"detail": "Another invoice run was in progress. Please try again."}, status=409)
        return Response({"created": created, "skipped_existing": skipped, "no_fee_items": no_items})


class PaymentCreateView(APIView):
    permission_classes = [only(*FINANCE_ROLES)]

    def post(self, request, pk):
        try:
            amount = Decimal(str(request.data.get("amount"))).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            raise ValidationError({"amount": "Enter the amount received."})
        if not amount.is_finite() or amount <= 0:
            raise ValidationError({"amount": "Amount must be greater than zero."})
        method = request.data.get("method")
        if method not in Payment.Method.values:
            raise ValidationError({"method": "Choose how it was paid."})
        received = parse_date(request.data.get("received_on"), "receivedOn") or datetime.date.today()
        with transaction.atomic():
            inv = Invoice.objects.select_for_update().filter(id=pk).first()
            if inv is None:
                raise NotFound()
            paid = sum((p.amount for p in inv.payments.filter(is_void=False)), ZERO)
            if amount > inv.total - paid:
                raise ValidationError({"amount": f"That is more than the balance of {inv.total - paid}."})
            pay = Payment.objects.create(invoice=inv, amount=amount, method=method,
                                         reference=str(request.data.get("reference") or "")[:100],
                                         received_on=received, recorded_by_id=request.user.id)
            queue_payment_received(pay, inv, inv.total - paid - amount, school_currency())
        inv = Invoice.objects.select_related("student__school_class", "term").get(id=pk)
        return Response(invoice_dict(inv, detail=True), status=201)


class PaymentVoidView(APIView):
    permission_classes = [only(*FINANCE_ROLES)]

    def post(self, request, pk):
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Give a reason for voiding this payment."})
        p = Payment.objects.filter(id=pk).first()
        if p is None:
            raise NotFound()
        if p.is_void:
            return Response({"detail": "This payment is already void."}, status=409)
        p.is_void, p.void_reason = True, reason[:200]
        p.save()
        inv = Invoice.objects.select_related("student__school_class", "term").get(id=p.invoice_id)
        return Response(invoice_dict(inv, detail=True))


class FinanceSummaryView(APIView):
    permission_classes = [role_permission(OFFICE, OFFICE)]

    def get(self, request):
        term = current_term_or_param(request)
        if term is None:
            return Response({"term": None})
        return Response({"term": {"id": str(term.id), "name": term.name}, **finance_summary(term)})
