import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import apiClient from "./apiClient";
import Icon from "./components/Icon";
import ErrorBoundary from "./components/ErrorBoundary";
import UserMenu from "./components/UserMenu";
import ThemePicker from "./components/ThemePicker";
import "./theme";
import ProfilePage from "./pages/ProfilePage";
import AttendancePage from "./pages/AttendancePage";
import AssignmentsPage from "./pages/AssignmentsPage";
import ConductPage from "./pages/ConductPage";
import AnnouncementsPage from "./pages/AnnouncementsPage";
import ReportsPage from "./pages/ReportsPage";
import ChatPage from "./pages/ChatPage";
import LeavePage from "./pages/LeavePage";
import TransportPage from "./pages/TransportPage";
import AccommodationPage from "./pages/AccommodationPage";
import InfirmaryPage from "./pages/InfirmaryPage";
import OptionalServicesPage from "./pages/OptionalServicesPage";
import ApplyPage from "./pages/ApplyPage";
import AdmissionsPage from "./pages/AdmissionsPage";
import LibraryPage from "./pages/LibraryPage";
import LmsPage from "./pages/LmsPage";
import FinancialStatementsPage from "./pages/FinancialStatementsPage";
import SchoolSitePage from "./pages/SchoolSitePage";
import SiteManagerPage from "./pages/SiteManagerPage";
import StudentPortal from "./pages/StudentPortal";
import PayrollPage from "./pages/PayrollPage";
import { ErrorBox } from "./components/ui";
import { ROLE_LABELS } from "./format";
import AccountingPage from "./pages/AccountingPage";
import BillingPage from "./pages/BillingPage";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import ClassTeacherCompile from "./pages/CompilePage";
import ComingSoon from "./pages/ComingSoon";
import Dashboard from "./pages/Dashboard";
import ImportPage from "./pages/ImportPage";
import InvoiceDetailPage from "./pages/InvoiceDetailPage";
import InvoicesPage from "./pages/InvoicesPage";
import LoginPage from "./pages/LoginPage";
import OnlinePaymentsPage from "./pages/OnlinePaymentsPage";
import ParentChildPage from "./pages/ParentChildPage";
import { PayReturnPage, SimulatedCheckoutPage } from "./pages/PayReturnPage";
import PromotionPage from "./pages/PromotionPage";
import * as R from "./pages/resources";
import ReportCardsPage from "./pages/ReportCardsPage";
import ResultsEntryPage from "./pages/ResultsEntryPage";
import ResultsOverviewPage from "./pages/ResultsOverviewPage";
import ReviewPage from "./pages/ReviewPage";
import SettingsPage from "./pages/SettingsPage";
import WhatsAppPage from "./pages/WhatsAppPage";

/** Icon for each menu entry */
const iconMap = {
  "/": "dashboard", "/students": "users", "/guardians": "users", "/family-links": "users", "/users": "users", "/allocations": "users",
  "/import": "file", "/years": "file", "/terms": "file", "/report-cards": "file", "/soon/payroll": "file",
  "/grades": "grad", "/classes": "grad", "/subjects": "grad", "/results/overview": "grad", "/results/enter": "grad", "/results/compile": "grad",
  "/grading": "check", "/promotion": "check",
  "/fee-items": "banknote", "/invoices": "banknote", "/online-payments": "banknote", "/accounting": "book", "/billing": "wallet",
  "/whatsapp": "message", "/settings": "settings",
  "/chat": "message", "/transport": "truck", "/accommodation": "shield", "/infirmary": "alert", "/optional-services": "banknote", "/admissions": "users", "/library": "book", "/learning": "grad", "/statements": "file", "/website": "dashboard", "/leave": "calendar", "/payroll": "file", "/attendance": "check", "/assignments": "book", "/conduct": "alert", "/announcements": "message", "/reports": "dashboard",
};

/** What each role sees in the menu. Teachers also get items based on what they have been assigned */
export function buildNav(me) {
  const home = { section: null, items: [{ to: "/", label: "Dashboard" }] };
  switch (me.role) {
    case "ADMIN":
      return [home,
        { section: "People", items: [
          { to: "/students", label: "Students" }, { to: "/guardians", label: "Guardians" },
          { to: "/family-links", label: "Family links" }, { to: "/users", label: "Staff & users" }, { to: "/import", label: "Bulk import" },
        ] },
        { section: "Academic setup", items: [
          { to: "/years", label: "Academic years" }, { to: "/terms", label: "Terms" },
          { to: "/grades", label: "Grade levels" }, { to: "/classes", label: "Classes" }, { to: "/subjects", label: "Subjects" },
          { to: "/allocations", label: "Subject teachers" }, { to: "/grading", label: "Grading scale" }, { to: "/promotion", label: "Year-end promotion" },
        ] },
        { section: "Results", items: [
          { to: "/results/overview", label: "Results overview" }, { to: "/report-cards", label: "Report cards" },
        ] },
        { section: "Finance", items: [
          { to: "/fee-items", label: "Fee items" }, { to: "/optional-services", label: "Optional services" }, { to: "/invoices", label: "Invoices & payments" },
          { to: "/online-payments", label: "Online payments" }, { to: "/accounting", label: "Accounting & ledger" }, { to: "/website", label: "School website" }, { to: "/statements", label: "Financial statements" },
          { to: "/payroll", label: "Payroll" },
        ] },
        { section: "School", items: [
          { to: "/reports", label: "Dashboard reports" }, { to: "/attendance", label: "Attendance" }, { to: "/assignments", label: "Assignments" },
          { to: "/conduct", label: "Conduct & discipline" }, { to: "/announcements", label: "Announcements" },
          { to: "/transport", label: "Transport" }, { to: "/accommodation", label: "Boarding" }, { to: "/infirmary", label: "Sick bay" }, { to: "/admissions", label: "Admissions" }, { to: "/library", label: "Library" }, { to: "/learning", label: "Learning" }, { to: "/leave", label: "Leave & approvals" },
          { to: "/billing", label: "Subscription & billing" }, { to: "/whatsapp", label: "WhatsApp" }, { to: "/settings", label: "School settings" },
        ] },
      ];
    case "HEADMASTER":
      return [home,
        { section: "School", items: [
          { to: "/students", label: "Students" }, { to: "/classes", label: "Classes" }, { to: "/subjects", label: "Subjects" },
          { to: "/whatsapp", label: "WhatsApp messages" },
        ] },
        { section: "Results", items: [
          { to: "/results/overview", label: "Approve results" }, { to: "/report-cards", label: "Report cards" },
          { to: "/reports", label: "Dashboard reports" }, { to: "/attendance", label: "Attendance" }, { to: "/assignments", label: "Assignments" },
          { to: "/conduct", label: "Conduct & discipline" }, { to: "/announcements", label: "Announcements" }, { to: "/leave", label: "Leave & approvals" }, { to: "/transport", label: "Transport" },
        ] },
        { section: "Finance", items: [
          { to: "/invoices", label: "Fees overview" }, { to: "/online-payments", label: "Online payments" },
        ] },
      ];
    case "FINANCE":
      return [home,
        { section: "People", items: [{ to: "/students", label: "Students" }] },
        { section: "Finance", items: [
          { to: "/fee-items", label: "Fee items" }, { to: "/optional-services", label: "Optional services" }, { to: "/invoices", label: "Invoices & payments" },
          { to: "/online-payments", label: "Online payments" }, { to: "/accounting", label: "Accounting & ledger" }, { to: "/statements", label: "Financial statements" },
          { to: "/whatsapp", label: "WhatsApp messages" }, { to: "/announcements", label: "Announcements" },
        ] },
      ];
    case "TEACHER": {
      const work = [{ to: "/classes", label: "My classes" }, { to: "/students", label: "My students" }];
      if (me.teaching.length) work.push({ to: "/results/enter", label: "Enter results" });
      work.push({ to: "/attendance", label: "Attendance" }, { to: "/assignments", label: "Assignments" }, { to: "/conduct", label: "Conduct & discipline" }, { to: "/announcements", label: "Announcements" }, { to: "/leave", label: "My leave" }, { to: "/library", label: "Library" }, { to: "/learning", label: "Learning" }, { to: "/transport", label: "Transport" }, { to: "/accommodation", label: "Boarding (wardens)" }, { to: "/infirmary", label: "Sick bay" }, { to: "/library", label: "Library" }, { to: "/learning", label: "Learning" });
      if (me.classTeacherOf.length) work.push({ to: "/results/compile", label: "Compile class results" }, { to: "/report-cards", label: "Report cards" }, { to: "/reports", label: "Class dashboard" });
      return [home, { section: "My work", items: work }];
    }
    case "STUDENT":
      return [{ section: "My portal", items: [{ to: "/", label: "Home" }, { to: "/my/results", label: "Results" }, { to: "/my/fees", label: "Fees & pay" }, { to: "/my/attendance", label: "Attendance" }, { to: "/my/learning", label: "Learning" }, { to: "/my/library", label: "Library" }, { to: "/my/conduct", label: "Conduct" }, { to: "/my/news", label: "News" }] }];
    default:
      return [home, { section: "Messages", items: [{ to: "/announcements", label: "Announcements" }] }];
  }
}

function pageFor(path, me) {
  const map = {
    "/": <Dashboard me={me} />,
    "/students": <R.Students me={me} />, "/guardians": <R.Guardians />, "/family-links": <R.FamilyLinks />,
    "/users": <R.Users />, "/years": <R.Years />, "/terms": <R.Terms />, "/grades": <R.Grades />, "/classes": <R.Classes me={me} />,
    "/subjects": <R.Subjects me={me} />, "/allocations": <R.Allocations />, "/grading": <R.Grading />,
    "/results/overview": <ResultsOverviewPage />, "/results/enter": <ResultsEntryPage me={me} />, "/results/compile": <ClassTeacherCompile me={me} />,
    "/online-payments": <OnlinePaymentsPage me={me} />, "/whatsapp": <WhatsAppPage me={me} />,
    "/import": <ImportPage />, "/promotion": <PromotionPage />, "/report-cards": <ReportCardsPage me={me} />,
    "/fee-items": <R.FeeItems me={me} />, "/invoices": <InvoicesPage me={me} />, "/settings": <SettingsPage />,
    "/accounting": <AccountingPage me={me} />, "/attendance": <AttendancePage me={me} />, "/assignments": <AssignmentsPage />,
    "/chat": <ChatPage me={me} />, "/transport": <TransportPage me={me} />, "/accommodation": <AccommodationPage me={me} />, "/infirmary": <InfirmaryPage />, "/optional-services": <OptionalServicesPage me={me} />, "/admissions": <AdmissionsPage />, "/library": <LibraryPage me={me} />, "/learning": <LmsPage me={me} />, "/statements": <FinancialStatementsPage me={me} />, "/my/results": <StudentPortal tab="results" />, "/my/fees": <StudentPortal tab="fees" />, "/my/attendance": <StudentPortal tab="attendance" />, "/my/learning": <StudentPortal tab="learning" />, "/my/library": <StudentPortal tab="library" />, "/my/conduct": <StudentPortal tab="conduct" />, "/my/news": <StudentPortal tab="news" />, "/website": <SiteManagerPage />, "/leave": <LeavePage me={me} />, "/payroll": <PayrollPage me={me} />,
    "/conduct": <ConductPage me={me} />, "/announcements": <AnnouncementsPage me={me} />, "/reports": <ReportsPage />, "/billing": <BillingPage me={me} />,
    "/soon/payroll": <ComingSoon item="payroll" />,
  };
  return map[path];
}

function Shell() {
  const [me, setMe] = useState(null);
  const [failed, setFailed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const loadMe = () => apiClient.get("/me").then((r) => setMe(r.data)).catch(() => setFailed(true));
  useEffect(() => { loadMe(); }, []);

  if (failed) return <div className="page"><ErrorBox message="Could not load your account. Is the server running?" /></div>;
  if (!me) return <div className="page muted">Loading…</div>;

  if (me.mustChangePassword) {
    return <div className="login-wrap"><ChangePasswordPage forced onDone={loadMe} /></div>;
  }

  const nav = [...buildNav(me), { section: "Messages", items: [{ to: "/chat", label: "Chat" }] }];
  const items = nav.flatMap((s) => s.items);
  const current = items.find((i) => i.to === location.pathname);
  const logout = () => { localStorage.removeItem("token"); navigate("/login"); };
  const staffRoles = ["ADMIN", "HEADMASTER"];

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          {me.schoolLogo ? <img className="brand-logo" src={me.schoolLogo} alt="" /> : <div className="brand-mark">{(me.schoolName || "S").charAt(0)}</div>}
          <div className="brand-text">
            <span className="brand-name">{me.schoolName || "School"}</span>
            <span className="brand-sub">Powered by Nimbus iSukulu</span>
          </div>
        </div>
        <nav style={{ flex: 1, overflowY: "auto" }}>
          {nav.map((sec, i) => (
            <div key={i} className="nav-section">
              {sec.section && <div className="nav-title">{sec.section}</div>}
              {sec.items.map((it) => (
                <NavLink key={it.to} to={it.to} end className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}>
                  <Icon name={iconMap[it.to] || "file"} size={18} />
                  <span style={{ flex: 1 }}>{it.label}</span>
                  {it.soon && <span className="soon">soon</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div style={{ paddingTop: 16, borderTop: "1px solid var(--border-light)", marginTop: 16 }}>
          <button className="nav-link" onClick={logout} style={{ width: "100%", border: "none", background: "none", cursor: "pointer" }}>
            <Icon name="logout" size={18} />
            <span>Log out</span>
          </button>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <span className="topbar-title">{current?.label || ""}</span>
          <div className="topbar-right">
            <ThemePicker />
            <UserMenu me={me} onProfile={() => navigate("/profile")} onChangePassword={() => navigate("/change-password")} onLogout={logout} />
          </div>
        </header>
        <main className="content">
          <ErrorBoundary resetKey={location.pathname}>
          <Routes>
            {items.map((it) => <Route key={it.to} path={it.to} element={pageFor(it.to, me)} />)}
            {staffRoles.includes(me.role) && <Route path="/results/review/:classId/:termId" element={<ReviewPage />} />}
            {["ADMIN", "HEADMASTER", "FINANCE"].includes(me.role) && <Route path="/invoices/:id" element={<InvoiceDetailPage me={me} />} />}
            {me.role === "PARENT" && <Route path="/children/:id" element={<ParentChildPage me={me} />} />}
            {me.role === "PARENT" && <Route path="/pay/return" element={<PayReturnPage />} />}
            {me.role === "PARENT" && <Route path="/pay/simulated/:id" element={<SimulatedCheckoutPage />} />}
            {me.role === "ADMIN" && <Route path="/billing/return" element={<BillingPage me={me} />} />}
            <Route path="/profile" element={<ProfilePage me={me} onChangePassword={() => navigate("/change-password")} />} />
            <Route path="/change-password" element={<ChangePasswordPage onDone={() => {}} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}

function RequireAuth({ children }) {
  return localStorage.getItem("token") ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/apply/:slug" element={<ApplyPage />} />
      <Route path="/site/:slug" element={<SchoolSitePage />} />
      <Route path="/*" element={<RequireAuth><Shell /></RequireAuth>} />
    </Routes>
  );
}
