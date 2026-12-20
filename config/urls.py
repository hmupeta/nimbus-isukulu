from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework.routers import SimpleRouter

from academics import views as acad
from bulkimport import views as imp
from accounts import views as acc
from accounting import api as acct
from billing import api as bill
from payroll import api as pay_api
from attendance import api as att
from announcements import api as ann
from conduct import api as cond
from dashboards import api as dash
from leave import api as lv
from chat import api as chat_api
from transport import api as tr
from accommodation import api as acc_api
from schoolsetup import api as school_api
from infirmary import api as inf_api
from fees import api_optin as optin_api
from admissions import api as adm_api
from library import api as lib_api
from lms import api as lms_api
from accounting import statements_api as stmt_api
from schoolsite import seo
from studentportal import api as sp
from schoolsite import api as site
from fees import views as fees
from notifications import api as wa
from payments import api as pay
from portal import views as portal
from reports import views as rep
from students import views as stu
import os
from django.conf import settings as dj_settings
from django.db import connection
from django.http import JsonResponse

def db_diagnostics(request):
    """Temporary. Shows what the live server sees. Needs DIAG_TOKEN. Remove after use."""
    token = os.environ.get("DIAG_TOKEN", "")
    if not token or request.GET.get("token") != token:
        return JsonResponse({"error": "not found"}, status=404)
    from tenancy.models import Tenant
    db = dj_settings.DATABASES["default"]
    with connection.cursor() as cur:
        cur.execute("SELECT current_user, current_database()")
        user, name = cur.fetchone()
    return JsonResponse({
        "connected_as": user,
        "database": name,
        "db_host": db.get("HOST"),
        "tenants": list(Tenant.objects.values("slug", "status")),
        "school_code_header_received": request.headers.get("X-Tenant-Slug"),
        "tenancy_middleware": [m for m in dj_settings.MIDDLEWARE if "tenancy" in m],
    })

router = SimpleRouter(trailing_slash=False)
router.register("users", acc.UserViewSet, basename="user")
router.register("grade-levels", stu.GradeLevelViewSet, basename="grade-level")
router.register("academic-years", stu.AcademicYearViewSet, basename="academic-year")
router.register("terms", stu.TermViewSet, basename="term")
router.register("classes", stu.SchoolClassViewSet, basename="class")
router.register("students", stu.StudentViewSet, basename="student")
router.register("guardians", stu.GuardianViewSet, basename="guardian")
router.register("student-guardians", stu.StudentGuardianViewSet, basename="student-guardian")
router.register("subjects", acad.SubjectViewSet, basename="subject")
router.register("allocations", acad.AllocationViewSet, basename="allocation")
router.register("grade-scale", acad.GradeScaleViewSet, basename="grade-scale")
router.register("fee-items", fees.FeeItemViewSet, basename="fee-item")
router.register("payroll/staff", pay_api.StaffViewSet, basename="staff")


def health(request):
    return JsonResponse({"status": "UP"})


def landing(request):
    """Public marketing page for schools, at /welcome."""
    path = settings.BASE_DIR / "landing" / "index.html"
    return HttpResponse(path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")


def spa(request, *args, **kwargs):
    """Any non-API address returns the React app; React Router then shows the right screen."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        return HttpResponse("Frontend is not built (frontend/dist is missing).", status=404)
    return FileResponse(open(index, "rb"), content_type="text/html")


urlpatterns = [
    path("api/health", health),
    path("api/auth/login", acc.LoginView.as_view()),
    path("api/me", acc.MeView.as_view()),
    path("api/me/password", acc.ChangePasswordView.as_view()),
    path("api/dashboard", acc.DashboardView.as_view()),
    path("api/settings", acc.SettingsView.as_view()),
    # bulk import, promotion
    path("api/import/templates/<str:kind>", imp.TemplateView.as_view()),
    path("api/import/students", imp.ImportStudentsView.as_view()),
    path("api/import/staff", imp.ImportStaffView.as_view()),
    path("api/promotions", stu.PromotionView.as_view()),
    # results workflow
    path("api/gradebook", acad.GradebookView.as_view()),
    path("api/gradebook/submit", acad.GradebookSubmitView.as_view()),
    path("api/compile", acad.MatrixView.as_view()),
    path("api/compile/return", acad.CompileReturnView.as_view()),
    path("api/compile/submit", acad.CompileSubmitView.as_view()),
    path("api/results/<uuid:pk>", acad.AdjustResultView.as_view()),
    path("api/approval/approve", acad.ApproveView.as_view()),
    path("api/approval/return", acad.ApprovalReturnView.as_view()),
    path("api/results-overview", acad.OverviewView.as_view()),
    # report cards (PDF)
    path("api/report-cards/list", rep.ReportListView.as_view()),
    path("api/report-cards/class", rep.ClassReportView.as_view()),
    path("api/report-cards/student/<uuid:pk>", rep.StudentReportView.as_view()),
    # whatsapp
    path("api/whatsapp/settings", wa.SettingsView.as_view()),
    path("api/whatsapp/templates", wa.TemplatesView.as_view()),
    path("api/whatsapp/messages", wa.MessagesView.as_view()),
    path("api/whatsapp/messages/<uuid:pk>/retry", wa.RetryView.as_view()),
    path("api/whatsapp/test", wa.TestSendView.as_view()),
    path("api/invoices/reminders", wa.RemindersView.as_view()),
    path("api/webhooks/whatsapp/<slug:slug>", wa.WebhookView.as_view()),
    # fees
    path("api/invoices", fees.InvoiceListView.as_view()),
    path("api/invoices/generate", fees.GenerateInvoicesView.as_view()),
    path("api/invoices/<uuid:pk>", fees.InvoiceDetailView.as_view()),
    path("api/invoices/<uuid:pk>/payments", fees.PaymentCreateView.as_view()),
    path("api/payments/<uuid:pk>/void", fees.PaymentVoidView.as_view()),
    path("api/finance/summary", fees.FinanceSummaryView.as_view()),
    # online payments
    path("api/parent/payment-options", pay.OptionsView.as_view()),
    path("api/parent/invoices/<uuid:pk>/pay", pay.PayView.as_view()),
    path("api/parent/payments/<uuid:pk>", pay.AttemptView.as_view()),
    path("api/payments/settings", pay.SettingsView.as_view()),
    path("api/accounting/accounts", acct.AccountsView.as_view()),
    path("api/accounting/trial-balance", acct.TrialBalanceView.as_view()),
    path("api/accounting/ledger/<str:code>", acct.LedgerView.as_view()),
    path("api/accounting/journal", acct.JournalView.as_view()),
    path("api/accounting/journal/<uuid:pk>/reverse", acct.ReverseView.as_view()),
    path("api/payroll/statutory", pay_api.StatutoryView.as_view()),
    path("api/payroll/runs", pay_api.RunsView.as_view()),
    path("api/payroll/runs/<uuid:pk>", pay_api.RunDetailView.as_view()),
    path("api/payroll/runs/<uuid:pk>/approve", pay_api.ApproveView.as_view()),
    path("api/payroll/runs/<uuid:pk>/pay", pay_api.PayView.as_view()),
    path("api/attendance/register", att.RegisterView.as_view()),
    path("api/attendance/subject", att.SubjectAttendanceView.as_view()),
    path("api/attendance/staff", att.StaffAttendanceView.as_view()),
    path("api/assignments", att.AssignmentsView.as_view()),
    path("api/assignments/<uuid:pk>", att.AssignmentDetailView.as_view()),
    path("api/assignments/<uuid:pk>/scores", att.AssignmentScoresView.as_view()),
    path("api/insights/class", att.ClassInsightView.as_view()),
    path("api/parent/children/<uuid:pk>/attendance", att.ChildAttendanceView.as_view()),
    path("api/conduct/offence-types", cond.OffenceTypesView.as_view()),
    path("api/conduct/offences", cond.OffencesView.as_view()),
    path("api/conduct/offences/<uuid:pk>/void", cond.VoidOffenceView.as_view()),
    path("api/parent/children/<uuid:pk>/offences", cond.ChildOffencesView.as_view()),
    path("api/announcements/audiences", ann.AudiencesView.as_view()),
    path("api/announcements", ann.AnnouncementsView.as_view()),
    path("api/announcements/<uuid:pk>/read", ann.ReadAnnouncementView.as_view()),
    path("api/dashboards/reports", dash.ReportsView.as_view()),
    path("api/dashboards/head", dash.HeadDashboardView.as_view()),
    path("api/dashboards/class", dash.ClassDashboardView.as_view()),
    path("api/dashboards/subject", dash.SubjectDashboardView.as_view()),
    path("api/leave/types", lv.LeaveTypesView.as_view()),
    path("api/leave/requests", lv.LeaveRequestsView.as_view()),
    path("api/leave/requests/<uuid:pk>/decide", lv.LeaveDecideView.as_view()),
    path("api/leave/requests/<uuid:pk>/cancel", lv.CancelLeaveView.as_view()),
    path("api/leave/balance", lv.LeaveBalanceView.as_view()),
    path("api/chat/people", chat_api.PeopleView.as_view()),
    path("api/chat/conversations", chat_api.ConversationsView.as_view()),
    path("api/chat/conversations/<uuid:pk>/messages", chat_api.MessagesView.as_view()),
    path("api/chat/conversations/<uuid:pk>/read", chat_api.ReadView.as_view()),
    path("api/chat/messages/<uuid:pk>/file", chat_api.FileView.as_view()),
    path("api/transport/settings", tr.SettingsView.as_view()),
    path("api/transport/vehicles", tr.VehiclesView.as_view()),
    path("api/transport/routes", tr.RoutesView.as_view()),
    path("api/transport/routes/<uuid:pk>", tr.RouteDetailView.as_view()),
    path("api/transport/enrolments", tr.EnrolmentsView.as_view()),
    path("api/transport/enrolments/<uuid:pk>/end", tr.EndEnrolmentView.as_view()),
    path("api/transport/gate", tr.GateView.as_view()),
    path("api/transport/trips", tr.TripsView.as_view()),
    path("api/transport/trips/<uuid:pk>/manifest", tr.ManifestView.as_view()),
    path("api/transport/trips/<uuid:pk>/events", tr.TripEventView.as_view()),
    path("api/transport/trips/<uuid:pk>/end", tr.EndTripView.as_view()),
    path("api/parent/children/<uuid:pk>/transport", tr.ChildTransportView.as_view()),
    path("api/school/profile", school_api.SchoolProfileView.as_view()),
    path("api/public/schools/<slug:slug>/logo", school_api.PublicSchoolLogoView.as_view()),
    path("api/accommodation/residences", acc_api.ResidencesView.as_view()),
    path("api/accommodation/residences/<uuid:pk>", acc_api.ResidenceDetailView.as_view()),
    path("api/accommodation/rooms", acc_api.RoomsView.as_view()),
    path("api/accommodation/beds/<uuid:pk>/status", acc_api.BedStatusView.as_view()),
    path("api/accommodation/allocations", acc_api.AllocationsView.as_view()),
    path("api/accommodation/roll", acc_api.RollCallView.as_view()),
    path("api/accommodation/exeats", acc_api.ExeatsView.as_view()),
    path("api/accommodation/exeats/<uuid:pk>/<str:action>", acc_api.ExeatActionView.as_view()),
    path("api/parent/children/<uuid:pk>/exeats", acc_api.ChildExeatsView.as_view()),
    path("api/accommodation/allocations/<uuid:pk>/end", acc_api.EndAllocationView.as_view()),
    path("api/parent/children/<uuid:pk>/accommodation", acc_api.ChildAccommodationView.as_view()),
    path("api/infirmary/entries", inf_api.EntriesView.as_view()),
    path("api/infirmary/entries/<uuid:pk>", inf_api.EntryDetailView.as_view()),
    path("api/infirmary/entries/<uuid:pk>/notes", inf_api.NoteView.as_view()),
    path("api/infirmary/entries/<uuid:pk>/discharge", inf_api.DischargeView.as_view()),
    path("api/parent/children/<uuid:pk>/infirmary", inf_api.ChildInfirmaryView.as_view()),
    path("api/fees/optional-items", optin_api.OptionalItemsView.as_view()),
    path("api/fees/opt-in-students", optin_api.OptInStudentsView.as_view()),
    path("api/fees/opt-ins", optin_api.OptInSetView.as_view()),
    path("api/public/admissions/<slug:slug>/apply", adm_api.PublicApplyView.as_view()),
    path("api/public/admissions/<slug:slug>/classes", adm_api.PublicClassesView.as_view()),
    path("api/admissions/applications", adm_api.ApplicationsView.as_view()),
    path("api/admissions/applications/<uuid:pk>", adm_api.ApplicationDetailView.as_view()),
    path("api/admissions/applications/<uuid:pk>/move", adm_api.TransitionView.as_view()),
    path("api/library/books", lib_api.BooksView.as_view()),
    path("api/library/loans", lib_api.LoansView.as_view()),
    path("api/library/loans/<uuid:pk>/return", lib_api.ReturnView.as_view()),
    path("api/library/reservations", lib_api.ReservationsView.as_view()),
    path("api/library/reservations/<uuid:pk>/cancel", lib_api.CancelReservationView.as_view()),
    path("api/library/settings", lib_api.SettingsView.as_view()),
    path("api/parent/children/<uuid:pk>/library", lib_api.ChildLibraryView.as_view()),
    path("api/lms/courses", lms_api.CoursesView.as_view()),
    path("api/lms/courses/<uuid:pk>", lms_api.CourseDetailView.as_view()),
    path("api/lms/courses/<uuid:pk>/lessons", lms_api.LessonView.as_view()),
    path("api/lms/courses/<uuid:pk>/quizzes", lms_api.QuizView.as_view()),
    path("api/lms/courses/<uuid:pk>/progress", lms_api.ProgressView.as_view()),
    path("api/lms/quizzes/<uuid:pk>/attempts", lms_api.AttemptView.as_view()),
    path("api/lms/lessons/<uuid:pk>/complete", lms_api.CompleteLessonView.as_view()),
    path("api/parent/children/<uuid:pk>/learning", lms_api.ChildLearningView.as_view()),
    path("api/accounting/reports/<str:name>", stmt_api.ReportView.as_view()),
    path("api/accounting/budgets", stmt_api.BudgetView.as_view()),
    path("api/students/<uuid:pk>/login-account", sp.StudentLoginView.as_view()),
    path("api/student/me", sp.MeView.as_view()),
    path("api/student/summary", sp.SummaryView.as_view()),
    path("api/student/results", sp.ResultsView.as_view()),
    path("api/student/invoices", sp.InvoicesView.as_view()),
    path("api/student/payment-options", sp.PaymentOptionsView.as_view()),
    path("api/student/invoices/<uuid:pk>/pay", sp.PayView.as_view()),
    path("api/student/payments/<uuid:pk>", sp.PaymentStatusView.as_view()),
    path("api/student/attendance", sp.AttendanceView.as_view()),
    path("api/student/conduct", sp.ConductView.as_view()),
    path("api/student/library", sp.LibraryView.as_view()),
    path("api/student/learning", sp.LearningView.as_view()),
    path("api/student/announcements", sp.AnnouncementsView.as_view()),
    path("api/public/sites/<slug:slug>", site.PublicSiteView.as_view()),
    path("api/public/sites/<slug:slug>/news/<uuid:pk>", site.PublicNewsView.as_view()),
    path("api/public/sites/<slug:slug>/media/<str:kind>/<uuid:pk>", site.PublicMediaView.as_view()),
    path("api/site/settings", site.SiteSettingsView.as_view()),
    path("api/site/<str:kind>", site.ContentView.as_view()),
    path("api/site/<str:kind>/<uuid:pk>", site.ContentDetailView.as_view()),
    path("api/billing", bill.BillingView.as_view()),
    path("api/billing/invoices/<str:number>/pay", bill.PayInvoiceView.as_view()),
    path("api/billing/attempts/<uuid:pk>", bill.AttemptView.as_view()),
    path("api/billing/attempts/<uuid:pk>/cancel", bill.CancelAttemptView.as_view()),
    path("api/billing/attempts/<uuid:pk>/simulate", bill.SimulateAttemptView.as_view()),
    path("api/payments/mtn/sandbox-credentials", pay.MtnSandboxView.as_view()),
    path("api/payments/mtn/test", pay.MtnTestView.as_view()),
    path("api/payments/test-connection/<str:provider>", pay.TestConnectionView.as_view()),
    path("api/payments/online", pay.ListView.as_view()),
    path("api/payments/online/export", pay.ExportView.as_view()),
    path("api/payments/online/<uuid:pk>/check", pay.CheckView.as_view()),
    path("api/payments/online/<uuid:pk>/simulate", pay.SimulateView.as_view()),
    path("api/webhooks/payments/<slug:slug>/<str:token>", pay.WebhookView.as_view()),
    # parent portal
    path("api/parent/children", portal.ChildrenView.as_view()),
    path("api/parent/children/<uuid:pk>/invoices", portal.ChildInvoicesView.as_view()),
    path("api/parent/children/<uuid:pk>/results", portal.ChildResultsView.as_view()),
    path("api/", include(router.urls)),
    re_path(r"^assets/(?P<path>.*)$", serve, {"document_root": settings.FRONTEND_DIST / "assets"}),
    re_path(r"^(?P<path>favicon\.svg|favicon\.ico|favicon-(?:16|32|48)\.png|apple-touch-icon\.png|icon-512\.png|mark\.svg|logo\.svg)$", serve, {"document_root": settings.FRONTEND_DIST}),
    path("welcome", landing),
    path("welcome/", landing),
    path("robots.txt", seo.robots),
    path("sitemap.xml", seo.sitemap),
    path("site/<slug:slug>", seo.school_page),
    re_path(r"^(?!api/).*$", spa),
    path("api/health/db", db_diagnostics),
]
