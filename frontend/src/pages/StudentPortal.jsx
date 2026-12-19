import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import apiClient from "../apiClient";
import { BarChart, Donut } from "../components/Charts";
import Icon from "../components/Icon";
import { ErrorBox, InfoBox } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

const TABS = [["overview", "Home", "dashboard"], ["results", "Results", "grad"], ["fees", "Fees & pay", "banknote"], ["attendance", "Attendance", "check"],
  ["learning", "Learning", "book"], ["library", "Library", "book"], ["conduct", "Conduct", "alert"], ["news", "News", "message"]];

/** The student's own portal. A student sees only their own record, and only what the school has approved or published. */
export default function StudentPortal({ tab: forced }) {
  const loc = useLocation();
  const tab = forced || loc.pathname.replace("/my/", "").replace("/my", "overview") || "overview";
  const [me, setMe] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get("/student/me").then((r) => setMe(r.data)).catch((e) => setError(errorText(e))); }, []);
  const siteUrl = me?.siteSlug ? `${window.location.origin}/site/${me.siteSlug}` : null;
  return (
    <div className="page student-portal">
      <section className="sp-hero">
        <div>
          <div className="sp-kicker">Student portal</div>
          <h1>Hello, {me?.name?.split(" ")[0] || "there"}</h1>
          <p>{me ? `${me.className || "No class yet"} · ${me.admissionNo}` : " "}</p>
        </div>
        <div style={{ textAlign: "right" }}><Icon name="grad" size={56} />{siteUrl && <div><a className="sp-site" href={siteUrl} target="_blank" rel="noreferrer">Visit our school website</a></div>}</div>
      </section>
      <nav className="sp-tabs">{TABS.map(([k, l, ic]) => (
        <a key={k} href={k === "overview" ? "/" : `/my/${k}`} className={tab === k ? "on" : ""}><Icon name={ic} size={15} /> {l}</a>
      ))}</nav>
      <ErrorBox message={error} />
      {tab === "overview" && <Overview />}
      {tab === "results" && <Results />}
      {tab === "fees" && <Fees />}
      {tab === "attendance" && <Attendance />}
      {tab === "learning" && <Learning />}
      {tab === "library" && <Library />}
      {tab === "conduct" && <Conduct />}
      {tab === "news" && <News />}
    </div>
  );
}

function useData(url) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { apiClient.get(url).then((r) => setD(r.data)).catch((e) => setErr(errorText(e))); }, [url]);
  return [d, err];
}

function Tile({ label, value, tone }) {
  return <div className={`sp-tile ${tone || ""}`}><div className="sp-val">{value}</div><div className="sp-lab">{label}</div></div>;
}

function Overview() {
  const [s, err] = useData("/student/summary");
  const [news] = useData("/student/announcements");
  if (!s) return <ErrorBox message={err} />;
  return (<>
    <div className="sp-tiles">
      <Tile label="Fee balance" value={money(s.balance, "ZMW")} tone={s.balance > 0 ? "warn" : "ok"} />
      <Tile label="Attendance" value={s.attendancePct != null ? `${s.attendancePct}%` : "—"} />
      <Tile label="Results average" value={s.resultsAverage != null ? `${s.resultsAverage}%` : "—"} />
      <Tile label="Books out" value={s.booksOut} />
      <Tile label="Courses to study" value={s.learningCourses} />
    </div>
    <section className="sp-card"><h3>Latest from school</h3>
      {(news || []).slice(0, 3).map((n) => <div key={n.id} className="sp-news"><strong>{n.title}</strong><div className="muted small">{n.from} · {fmtDate(n.at?.slice(0, 10))}</div><p>{n.body}</p></div>)}
      {news && news.length === 0 && <p className="muted">Nothing new yet.</p>}
    </section>
  </>);
}

function Results() {
  const [rows, err] = useData("/student/results");
  if (!rows) return <ErrorBox message={err} />;
  if (rows.length === 0) return <section className="sp-card"><p className="muted">Results appear here once the school has approved them.</p></section>;
  return rows.map((g, i) => (
    <section key={i} className="sp-card"><h3>{g.termName} <span className="muted small">· average {g.average}%</span></h3>
      <BarChart data={g.rows.map((r) => ({ label: r.subject, value: r.score }))} labelKey="label" valueKey="value" max={100} unit="%" />
      <table className="data-table"><tbody>{g.rows.map((r, j) => <tr key={j}><td>{r.subject}</td><td className="num">{r.score}%</td><td className="muted">{r.comment}</td></tr>)}</tbody></table>
    </section>
  ));
}

function Fees() {
  const [invs, err] = useData("/student/invoices");
  const [opts] = useData("/student/payment-options");
  const [pay, setPay] = useState(null);   // invoice being paid
  const [f, setF] = useState({ amount: "", method: "", phone: "", email: "" });
  const [status, setStatus] = useState(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  if (!invs) return <ErrorBox message={err} />;

  async function start(e) {
    e.preventDefault(); setBusy(true); setMsg("");
    try {
      const r = await apiClient.post(`/student/invoices/${pay.id}/pay`, { amount: Number(f.amount), method: f.method, phone: f.phone, email: f.email });
      setStatus({ id: r.data.attemptId, text: "Waiting for your confirmation…" });
      poll(r.data.attemptId);
    } catch (e2) { setMsg(errorText(e2)); setBusy(false); }
  }
  async function poll(id, tries = 0) {
    try {
      const r = await apiClient.get(`/student/payments/${id}`);
      const s = r.data.status;
      if (s === "SUCCEEDED" || s === "FAILED" || s === "CANCELLED" || tries > 40) {
        setStatus(null); setBusy(false); setPay(null);
        setMsg(s === "SUCCEEDED" ? "Payment received. Thank you." : s === "FAILED" ? "The payment did not go through. Try again." : "Payment still pending. It will update here when confirmed.");
        apiClient.get("/student/invoices").then(() => window.location.reload());
        return;
      }
      setStatus({ id, text: "Waiting for your confirmation…" });
      setTimeout(() => poll(id, tries + 1), 4000);
    } catch (e) { setMsg(errorText(e)); setBusy(false); }
  }

  return (<>
    {msg && <InfoBox tone="success" message={msg} />}
    {invs.length === 0 && <section className="sp-card"><p className="muted">No fee invoices yet.</p></section>}
    {invs.map((i) => (
      <section key={i.id} className="sp-card">
        <div className="sp-row"><div><h3>{i.term} · invoice {i.number}</h3><div className="muted small">Issued {fmtDate(i.issuedOn)}</div></div>
          <div className="sp-amt"><strong>{money(i.balance, "ZMW")}</strong><div className="muted small">to pay of {money(i.total, "ZMW")}</div></div></div>
        <table className="data-table"><tbody>{i.lines.map((l, j) => (
          <tr key={j}><td>{l.description}</td><td><span className={`chip ${l.kind === "OPTIONAL" ? "chip-info" : "chip-muted"}`}>{l.kind === "OPTIONAL" ? "optional" : "required"}</span></td><td className="num">{money(l.amount, "ZMW")}</td></tr>
        ))}</tbody></table>
        {i.balance > 0 && opts?.enabled && <button className="primary" onClick={() => { setPay(i); setF({ amount: i.balance, method: opts.methods[0]?.id || "", phone: "", email: "" }); }}>Pay online</button>}
        {i.balance > 0 && !opts?.enabled && <p className="muted small">Online payment is not switched on yet. Please pay at the school office.</p>}
        {i.balance <= 0 && <span className="chip chip-ok">Paid in full</span>}
      </section>
    ))}
    {pay && (
      <div className="sp-modal"><form className="sp-card sp-pay" onSubmit={start}>
        <h3>Pay {money(pay.balance, "ZMW")}</h3>
        {opts.testMode && <div className="alert alert-warn">Test mode: this is a simulation, no real money moves.</div>}
        <label className="field"><span>Amount</span><input type="number" min="1" max={pay.balance} step="0.01" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} required /></label>
        <label className="field"><span>How will you pay?</span><select value={f.method} onChange={(e) => setF({ ...f, method: e.target.value })}>{opts.methods.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}</select></label>
        {f.method !== "CARD" && <label className="field"><span>Mobile money number</span><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="0977 000 000" required /></label>}
        {f.method === "CARD" && <label className="field"><span>Email for your receipt</span><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required /></label>}
        {status && <div className="sp-wait">{status.text} Approve it on your phone if asked.</div>}
        <div className="form-actions"><button type="button" onClick={() => { setPay(null); setStatus(null); }} disabled={busy}>Cancel</button><button className="primary" disabled={busy}>{busy ? "Waiting…" : "Pay now"}</button></div>
      </form></div>
    )}
  </>);
}

function Attendance() {
  const [a, err] = useData("/student/attendance");
  if (!a) return <ErrorBox message={err} />;
  return (<>
    <div className="sp-tiles">
      <Tile label="At register" value={a.registerRate != null ? `${a.registerRate}%` : "—"} /><Tile label="In lessons" value={a.lessonRate != null ? `${a.lessonRate}%` : "—"} />
      <Tile label="Late" value={a.counts.LATE} tone="warn" /><Tile label="Absent" value={a.counts.ABSENT} tone="bad" />
    </div>
    <section className="sp-card"><h3>Recent</h3>
      <Donut parts={["PRESENT", "LATE", "ABSENT", "EXCUSED"].map((k) => ({ label: k.toLowerCase(), value: a.counts[k] || 0 }))} />
      <table className="data-table"><tbody>{a.recent.map((r, i) => <tr key={i}><td>{fmtDate(r.date)}</td><td>{r.where}</td><td>{r.status.toLowerCase()}</td></tr>)}</tbody></table>
    </section>
  </>);
}

function Learning() {
  const [rows, err] = useData("/student/learning");
  if (!rows) return <ErrorBox message={err} />;
  if (rows.length === 0) return <section className="sp-card"><p className="muted">No courses are published for your class yet.</p></section>;
  return rows.map((c, i) => (
    <section key={i} className="sp-card"><div className="sp-row"><div><h3>{c.course}</h3><div className="muted small">{c.subject} · {c.teacher}</div></div>
      <span className={`chip ${c.status === "needs help" ? "chip-bad" : c.status === "on track" ? "chip-ok" : "chip-muted"}`}>{c.status}</span></div>
      <div className="sp-bar"><span style={{ width: `${c.lessonsTotal ? Math.round(100 * c.lessonsDone / c.lessonsTotal) : 0}%` }} /></div>
      <div className="muted small">{c.lessonsDone} of {c.lessonsTotal} lessons{c.quizAverage != null ? ` · quiz average ${c.quizAverage}%` : ""}</div>
    </section>
  ));
}

function Library() {
  const [l, err] = useData("/student/library");
  if (!l) return <ErrorBox message={err} />;
  return (<section className="sp-card"><h3>Books out</h3>
    {l.out.length === 0 && <p className="muted">You have no books out.</p>}
    {l.out.map((b) => <div key={b.id} className="sp-row"><span>{b.book}</span><span className={b.overdue ? "text-red" : "muted"}>due {fmtDate(b.dueOn)}{b.overdue ? " · overdue" : ""}</span></div>)}
    {l.fines > 0 && <p className="text-red"><strong>Library fines: {money(l.fines, "ZMW")}</strong></p>}
  </section>);
}

function Conduct() {
  const [c, err] = useData("/student/conduct");
  if (!c) return <ErrorBox message={err} />;
  return (<section className="sp-card"><h3>Conduct record</h3>
    {c.records.length === 0 && <p className="muted">No conduct records. Keep it up.</p>}
    {c.records.map((r, i) => <div key={i} className={`sp-row ${r.voided ? "void" : ""}`}><div><strong>{r.type}</strong> <span className="muted small">{fmtDate(r.date)}</span>{r.description && <div className="small">{r.description}</div>}{r.actionTaken && <div className="muted small">Action: {r.actionTaken}</div>}</div>{r.voided && <span className="muted small">voided</span>}</div>)}
  </section>);
}

function News() {
  const [rows, err] = useData("/student/announcements");
  if (!rows) return <ErrorBox message={err} />;
  return rows.length === 0 ? <section className="sp-card"><p className="muted">No announcements yet.</p></section>
    : rows.map((n) => <section key={n.id} className="sp-card"><h3>{n.title}</h3><div className="muted small">{n.from} · {fmtDate(n.at?.slice(0, 10))}</div><p style={{ whiteSpace: "pre-wrap" }}>{n.body}</p></section>);
}
