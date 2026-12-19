import datetime
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from tenancy.viewsets import TenantModelViewSet

from . import service
from .models import PayrollRun, Payslip, StaffMember, StatutoryTable

ADMIN = ("ADMIN",)
VIEW = ("ADMIN", "FINANCE")


def table_dict(t):
    return {"id": str(t.id), "effectiveFrom": t.effective_from, "payeBands": t.paye_bands,
            "napsaEmployeeRate": float(t.napsa_employee_rate), "napsaEmployerRate": float(t.napsa_employer_rate),
            "napsaMonthlyCeiling": float(t.napsa_monthly_ceiling), "nhimaEmployeeRate": float(t.nhima_employee_rate),
            "nhimaEmployerRate": float(t.nhima_employer_rate), "napsaDeductibleForPaye": t.napsa_deductible_for_paye,
            "sourceNote": t.source_note, "confirmedBy": t.confirmed_by, "confirmedOn": t.confirmed_on}


class StatutoryView(APIView):
    """The rates in force. Changing them creates a new dated row, so past payslips keep the rates they were made with."""
    permission_classes = [only(*ADMIN)]

    def get(self, request):
        t = service.table_for(timezone.localdate())
        return Response({**table_dict(t), "history": [table_dict(x) for x in StatutoryTable.objects.all()]})

    def put(self, request):
        d = request.data
        try:
            eff = datetime.date.fromisoformat(str(d.get("effective_from") or timezone.localdate().isoformat()))
        except ValueError:
            raise ValidationError({"effectiveFrom": "Use the format YYYY-MM-DD."})
        bands = d.get("paye_bands") or []
        if not bands or str(bands[0].get("from")) not in ("0", "0.0", "0.00"):
            raise ValidationError({"payeBands": "The first band must start at 0."})
        prev = None
        for b in bands:
            try:
                rate = Decimal(str(b["rate"]))
                lo = Decimal(str(b["from"]))
                hi = None if b.get("to") in (None, "") else Decimal(str(b["to"]))
            except (KeyError, InvalidOperation):
                raise ValidationError({"payeBands": "Each band needs from, to and rate."})
            if rate < 0 or rate > 100 or (hi is not None and hi <= lo) or (prev is not None and lo != prev):
                raise ValidationError({"payeBands": "Bands must be continuous, rising, and rates between 0 and 100."})
            prev = hi
        if prev is not None:
            raise ValidationError({"payeBands": "The last band must have no upper limit."})
        fields = dict(paye_bands=bands, napsa_employee_rate=d.get("napsa_employee_rate", 5), napsa_employer_rate=d.get("napsa_employer_rate", 5),
                      napsa_monthly_ceiling=d.get("napsa_monthly_ceiling", "1708.20"), nhima_employee_rate=d.get("nhima_employee_rate", 1),
                      nhima_employer_rate=d.get("nhima_employer_rate", 1), napsa_deductible_for_paye=bool(d.get("napsa_deductible_for_paye", True)),
                      source_note=str(d.get("source_note") or "")[:300])
        if d.get("confirm"):
            fields.update(confirmed_by=request.user.full_name or "School admin", confirmed_on=timezone.localdate())
        t, _ = StatutoryTable.objects.update_or_create(effective_from=eff, defaults=fields)
        return Response(table_dict(t))


class StaffViewSet(TenantModelViewSet):
    model = StaffMember
    permission_classes = [only(*ADMIN)]
    search_fields = ("full_name", "staff_no")
    ordering = ("full_name",)
    duplicate_message = "A staff member with that staff number already exists."

    def get_queryset(self):
        return super().get_queryset()

    def to_dict(self, s):
        return {"id": str(s.id), "staffNo": s.staff_no, "fullName": s.full_name, "basicSalary": float(s.basic_salary),
                "allowances": s.allowances, "otherDeductions": s.other_deductions, "tpin": s.tpin, "napsaNo": s.napsa_no,
                "nhimaNo": s.nhima_no, "active": s.active}

    def list(self, request, *a, **k):
        return Response([self.to_dict(s) for s in self.get_queryset()])

    def create(self, request, *a, **k):
        d = request.data
        try:
            s = StaffMember.objects.create(staff_no=d["staff_no"], full_name=d["full_name"], basic_salary=Decimal(str(d["basic_salary"])),
                                           allowances=d.get("allowances") or [], other_deductions=d.get("other_deductions") or [],
                                           tpin=d.get("tpin", ""), napsa_no=d.get("napsa_no", ""), nhima_no=d.get("nhima_no", ""))
        except (KeyError, InvalidOperation) as e:
            raise ValidationError({"detail": f"Missing or invalid field: {e}"})
        return Response(self.to_dict(s), status=201)


def run_dict(r, with_slips=False):
    out = {"id": str(r.id), "periodYear": r.period_year, "periodMonth": r.period_month, "status": r.status,
           "totalNet": float(r.total_net), "totalEmployerCost": float(r.total_employer_cost),
           "statutoryFrom": r.statutory.effective_from, "approvedAt": r.approved_at, "paidAt": r.paid_at}
    if with_slips:
        out["payslips"] = [{"id": str(p.id), "staffId": str(p.staff_id), "fullName": p.staff.full_name, "staffNo": p.staff.staff_no,
                            "gross": float(p.gross), "net": float(p.net), **p.figures} for p in r.payslips.select_related("staff")]
    return out


class RunsView(APIView):
    permission_classes = [only(*VIEW)]

    def get(self, request):
        return Response([run_dict(r) for r in PayrollRun.objects.all()])

    def post(self, request):
        if request.user.role != "ADMIN":
            raise ValidationError({"detail": "Only the school admin can create a payroll run."})
        try:
            y, m = int(request.data["year"]), int(request.data["month"])
            if not 1 <= m <= 12:
                raise ValueError
        except (KeyError, ValueError, TypeError):
            raise ValidationError({"detail": "Give a year and a month from 1 to 12."})
        return Response(run_dict(service.create_run(y, m, request.user.id), True), status=201)


class RunDetailView(APIView):
    permission_classes = [only(*VIEW)]

    def get(self, request, pk):
        r = PayrollRun.objects.filter(id=pk).first()
        if r is None:
            raise NotFound()
        return Response(run_dict(r, True))


class ApproveView(APIView):
    permission_classes = [only(*ADMIN)]

    def post(self, request, pk):
        r = PayrollRun.objects.filter(id=pk).first()
        if r is None:
            raise NotFound()
        return Response(run_dict(service.approve(r, request.user.id), True))


class PayView(APIView):
    permission_classes = [only(*ADMIN)]

    def post(self, request, pk):
        r = PayrollRun.objects.filter(id=pk).first()
        if r is None:
            raise NotFound()
        return Response(run_dict(service.mark_paid(r), True))
