from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from portal.views import children_of
from students.models import Student, Term
from tenancy.viewsets import get_param, parse_uuid

from .models import FeeItem, FeeOptIn
from .optional import add_optional_line, has_optional_line, opted_item_ids

STAFF = ("ADMIN", "FINANCE")


class OptionalItemsView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        term = Term.objects.filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first()
        if term is None:
            raise NotFound()
        out = []
        for i in FeeItem.objects.filter(term=term, kind="OPTIONAL").order_by("name"):
            out.append({"id": str(i.id), "name": i.name, "amount": float(i.amount),
                        "optedIn": FeeOptIn.objects.filter(fee_item=i, withdrawn_at__isnull=True).count()})
        return Response(out)


class OptInStudentsView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        item = FeeItem.objects.filter(id=parse_uuid(get_param(request, "fee_item_id"), "feeItemId")).first()
        if item is None:
            raise NotFound()
        opted = set(str(x) for x in FeeOptIn.objects.filter(fee_item=item, withdrawn_at__isnull=True).values_list("student_id", flat=True))
        rows = [{"studentId": str(s.id), "name": f"{s.first_name} {s.last_name}", "className": s.school_class.name if s.school_class_id else "",
                 "optedIn": str(s.id) in opted}
                for s in Student.objects.filter(status="ACTIVE").select_related("school_class").order_by("last_name", "first_name")]
        return Response({"feeItem": item.name, "students": rows})


class OptInSetView(APIView):
    """Opt a student in to, or out of, an optional fee. Staff may do it for anyone; a parent for their own child."""
    permission_classes = [only(*STAFF, "PARENT")]

    def post(self, request):
        d = request.data
        st = Student.objects.filter(id=parse_uuid(d.get("student_id"), "studentId")).first()
        item = FeeItem.objects.filter(id=parse_uuid(d.get("fee_item_id"), "feeItemId")).first()
        if st is None or item is None:
            raise NotFound()
        if request.user.role == "PARENT" and not children_of(request.user.id).filter(id=st.id).exists():
            raise PermissionDenied("You can only opt your own child in.")
        if item.kind != "OPTIONAL":
            raise ValidationError({"feeItem": "Only optional fees need opting in. Mandatory fees apply to every student."})
        want = bool(d.get("opt_in"))
        optin = FeeOptIn.objects.filter(student=st, fee_item=item).first()
        if want:
            if optin is None:
                optin = FeeOptIn.objects.create(student=st, fee_item=item, by_id=request.user.id)
            elif optin.withdrawn_at:
                optin.withdrawn_at, optin.by_id = None, request.user.id
                optin.save()
            add_optional_line(optin)
        else:
            if optin is None or optin.withdrawn_at:
                return Response({"optedIn": False})
            if has_optional_line(optin):
                raise ValidationError({"detail": f"{item.name} is already on the invoice. Ask the bursar to issue a credit note to remove it."})
            optin.withdrawn_at, optin.by_id = timezone.now(), request.user.id
            optin.save()
        return Response({"optedIn": want, "feeItem": item.name, "student": f"{st.first_name} {st.last_name}"})
