from collections import OrderedDict

from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import SubjectResult
from academics.views import grade_lookup
from accounts.permissions import only
from fees.models import Invoice
from fees.services import annotate_paid
from fees.views import invoice_dict
from students.models import Student, StudentGuardian


def children_of(user_id):
    ids = StudentGuardian.objects.filter(guardian__user_id=user_id).values_list("student_id", flat=True)
    return Student.objects.filter(id__in=ids).select_related("school_class").order_by("first_name")


def own_child(request, pk):
    child = children_of(request.user.id).filter(id=pk).first()
    if child is None:
        raise NotFound()
    return child


class ChildrenView(APIView):
    permission_classes = [only("PARENT")]

    def get(self, request):
        kids = list(children_of(request.user.id))
        bal = {k.id: 0 for k in kids}
        for inv in annotate_paid(Invoice.objects.filter(student__in=kids)):
            bal[inv.student_id] += inv.total - inv.paid
        return Response([{"id": str(k.id), "name": f"{k.first_name} {k.last_name}", "admission_no": k.admission_no,
                          "class_name": k.school_class.name if k.school_class_id else None,
                          "balance": float(bal[k.id])} for k in kids])


class ChildInvoicesView(APIView):
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = own_child(request, pk)
        invs = Invoice.objects.filter(student=child).select_related("student__school_class", "term") \
            .order_by("-issued_on", "-number")
        return Response([invoice_dict(i, detail=True, include_void=False) for i in invs])


class ChildResultsView(APIView):
    """Parents only ever see APPROVED results."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = own_child(request, pk)
        grade = grade_lookup()
        groups = OrderedDict()
        rows = SubjectResult.objects.filter(student=child, status="APPROVED").select_related("subject", "term") \
            .order_by("-term__start_date", "subject__name")
        for r in rows:
            g = groups.setdefault(str(r.term_id), {"term_id": str(r.term_id), "term_name": r.term.name, "rows": [], "scores": []})
            g["rows"].append({"subject": r.subject.name, "score": float(r.score), "grade": grade(r.score), "comment": r.comment})
            g["scores"].append(float(r.score))
        out = []
        for g in groups.values():
            sc = g.pop("scores")
            g["average"] = round(sum(sc) / len(sc), 1)
            out.append(g)
        return Response(out)
