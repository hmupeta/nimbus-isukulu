import StudentPortal from "./StudentPortal";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, PageHeader, StatCard } from "../components/ui";
import { errorText, money } from "../format";
import { ClassAnalytics, HeadAnalytics, SubjectAnalytics } from "./Analytics";

function SiteLink({ slug }) {
  if (!slug) return null;
  const url = `${window.location.origin}/site/${slug}`;
  return <div className="card site-link"><div><strong>Our school website</strong><div className="small muted">News, events, photos and how to apply.</div></div><a className="primary site-open" href={url} target="_blank" rel="noreferrer">Visit our website</a></div>;
}

export default function Dashboard({ me }) {
  if (me.role === "STUDENT") return <StudentPortal tab="overview" />;
  const siteLink = me.role === "PARENT" ? <SiteLink slug={me.siteSlug} /> : null;
  const [d, setD] = useState(null);
  const [kids, setKids] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    apiClient.get("/dashboard").then((r) => setD(r.data)).catch((e) => setError(errorText(e)));
    if (me.role === "PARENT") apiClient.get("/parent/children").then((r) => setKids(r.data)).catch(() => {});
  }, [me.role]);

  if (error) return <div className="page"><ErrorBox message={error} /></div>;
  if (!d) return <div className="page muted">Loading…</div>;

  const firstName = (me.fullName || "").split(" ")[0];
  return (
    <div className="page">
      <PageHeader title={`Welcome, ${firstName}`}
        subtitle={`${me.schoolName}${d.term ? " · " + d.term.name : ""}`} />

      {d.warnings.map((w) => (
        <div key={w.text} className="alert alert-warn">{w.text} <Link to={w.to}>Fix it</Link></div>
      ))}

      <div className="stats">
        {d.stats.map((s) => <StatCard key={s.label} label={s.label} value={s.kind === "money" ? money(s.value, me.currency) : s.value} />)}
      </div>

      {siteLink}

      {["ADMIN", "HEADMASTER"].includes(me.role) && <HeadAnalytics />}
      {me.role === "TEACHER" && me.classTeacherOf?.length > 0 && <ClassAnalytics classId={me.classTeacherOf[0].id} />}
      {me.role === "TEACHER" && <SubjectAnalytics />}

      {me.role === "PARENT" && (
        <>
          <h2>My children</h2>
          <div className="card-grid">
            {kids.length === 0 && <p className="muted">No children are linked to your account yet. Please contact the school.</p>}
            {kids.map((k) => (
              <div key={k.id} className="card">
                <h3>{k.name}</h3>
                <p className="muted">{k.className || "No class"} · {k.admissionNo}</p>
                <p>Fees outstanding: <strong className={k.balance > 0 ? "text-red" : "text-green"}>{money(k.balance, me.currency)}</strong></p>
                <Link className="btn" to={`/children/${k.id}`}>Open</Link>
              </div>
            ))}
          </div>
        </>
      )}

      {d.tasks.length > 0 && (
        <>
          <h2>{me.role === "HEADMASTER" ? "Waiting for you" : "Your work this term"}</h2>
          <div className="table-wrap">
            <table className="data-table">
              <tbody>
                {d.tasks.map((t) => (
                  <tr key={t.label}>
                    <td>{t.label}</td>
                    <td><Badge status={t.status} /></td>
                    <td className="actions-col"><Link to={t.to}>Open</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {d.setup.length > 0 && (
        <>
          <h2>Setup checklist</h2>
          <p className="muted">Work down this list when you set up a new school. A tick means at least one record exists.</p>
          <ul className="checklist">
            {d.setup.map((s) => (
              <li key={s.label} className={s.count > 0 ? "done" : ""}>
                <span className="tick">{s.count > 0 ? "✓" : "○"}</span>
                <Link to={s.to}>{s.label}</Link>
                <span className="muted">{s.count}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
