import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

export default function InvoicesPage({ me }) {
  const canWrite = ["ADMIN", "FINANCE"].includes(me.role);
  const [terms, setTerms] = useState([]);
  const [grades, setGrades] = useState([]);
  const [termId, setTermId] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [rows, setRows] = useState(null);
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [gen, setGen] = useState(null);
  const [rem, setRem] = useState(null);
  const reqRef = useRef(0);

  useEffect(() => {
    apiClient.get("/terms").then((r) => {
      setTerms(r.data);
      setTermId((r.data.find((t) => t.isCurrent) || r.data[0])?.id || "");
    });
    apiClient.get("/grade-levels").then((r) => setGrades(r.data));
  }, []);

  const load = () => {
    if (!termId) return;
    const id = ++reqRef.current;
    apiClient.get("/invoices", { params: { termId, status: status || undefined, search: search || undefined } })
      .then((r) => { if (id === reqRef.current) { setRows(r.data); setError(""); } })
      .catch((e) => { if (id === reqRef.current) setError(errorText(e)); });
    apiClient.get("/finance/summary", { params: { termId } }).then((r) => { if (id === reqRef.current) setSummary(r.data); }).catch(() => {});
  };
  useEffect(() => { load(); }, [termId, status, search]); // eslint-disable-line react-hooks/exhaustive-deps

  async function generate(e) {
    e.preventDefault();
    try {
      const r = await apiClient.post("/invoices/generate", { termId: gen.termId, gradeLevelId: gen.gradeLevelId || null, dueDate: gen.dueDate || null });
      const d = r.data;
      setMessage(`Created ${d.created} invoice(s). ${d.skippedExisting} already existed. ${d.noFeeItems} student(s) had no applicable fee items.`);
      setGen(null); setTermId(gen.termId); load();
    } catch (err) { setGen((g) => ({ ...g, error: errorText(err) })); }
  }

  async function sendReminders(e) {
    e.preventDefault();
    try {
      const r = await apiClient.post("/invoices/reminders", { termId: rem.termId, overdueOnly: rem.overdueOnly });
      const d = r.data;
      setMessage(`Queued ${d.queued} reminder(s) from ${d.invoicesConsidered} unpaid invoice(s). ${d.skipped} skipped (no usable number, or the parent opted out). ${d.alreadySentThisWeek} already sent this week.`);
      setRem(null);
    } catch (err) { setRem((x) => ({ ...x, error: errorText(err) })); }
  }

  return (
    <div className="page">
      <PageHeader title="Invoices & payments" subtitle="Bill students each term and record the money received.">
        {canWrite && <button disabled={!termId} onClick={() => setRem({ termId, overdueOnly: false, error: "" })}>Send fee reminders</button>}
        {canWrite && <button className="primary" disabled={!termId} onClick={() => setGen({ termId, gradeLevelId: "", dueDate: "", error: "" })}>Generate invoices</button>}
      </PageHeader>

      {summary?.term && (
        <div className="stats">
          <StatCard label="Billed" value={money(summary.billed, me.currency)} />
          <StatCard label="Collected" value={money(summary.collected, me.currency)} />
          <StatCard label="Outstanding" value={money(summary.outstanding, me.currency)} />
          <StatCard label="Fully paid" value={`${summary.byStatus.PAID} of ${summary.invoices}`} />
        </div>
      )}

      <div className="filters">
        <select aria-label="Term" value={termId} onChange={(e) => setTermId(e.target.value)}>
          {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
        </select>
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option><option value="UNPAID">Unpaid</option><option value="PARTIAL">Part paid</option><option value="PAID">Paid</option>
        </select>
        <input placeholder="Search student or invoice…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>

      <ErrorBox message={error} />
      <InfoBox message={message} tone="success" />
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Invoice</th><th>Student</th><th>Class</th><th>Total</th><th>Paid</th><th>Balance</th><th>Status</th><th>Due</th></tr></thead>
          <tbody>
            {rows?.map((i) => (
              <tr key={i.id}>
                <td><Link to={`/invoices/${i.id}`}>{i.number}</Link></td>
                <td>{i.studentName}</td><td>{i.className || "—"}</td>
                <td>{money(i.total, me.currency)}</td><td>{money(i.paid, me.currency)}</td><td>{money(i.balance, me.currency)}</td>
                <td><Badge status={i.status} /></td><td>{fmtDate(i.dueDate)}</td>
              </tr>
            ))}
            {rows && rows.length === 0 && <tr><td colSpan={8} className="muted">No invoices for this term yet.{canWrite ? " Use “Generate invoices”." : ""}</td></tr>}
          </tbody>
        </table>
      </div>

      {rem && (
        <Modal title="Send fee reminders" onClose={() => setRem(null)}>
          <form className="form" onSubmit={sendReminders}>
            <p className="muted">Sends a WhatsApp reminder to the billing contact of every unpaid invoice. Each invoice gets at most one reminder a week.</p>
            <label className="field required"><span>Term</span>
              <select value={rem.termId} onChange={(e) => setRem({ ...rem, termId: e.target.value })} required>
                {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
              </select></label>
            <label className="field check"><input type="checkbox" checked={rem.overdueOnly} onChange={(e) => setRem({ ...rem, overdueOnly: e.target.checked })} />
              <span>Only invoices that are past their due date</span></label>
            <ErrorBox message={rem.error} />
            <div className="form-actions"><button type="button" onClick={() => setRem(null)}>Cancel</button><button className="primary">Send reminders</button></div>
          </form>
        </Modal>
      )}

      {gen && (
        <Modal title="Generate invoices" onClose={() => setGen(null)}>
          <form className="form" onSubmit={generate}>
            <p className="muted">One invoice per active student, built from the fee items for the term. Students who already have an invoice are skipped.</p>
            <label className="field required"><span>Term</span>
              <select value={gen.termId} onChange={(e) => setGen({ ...gen, termId: e.target.value })} required>
                {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
              </select></label>
            <label className="field"><span>Grade level</span>
              <select value={gen.gradeLevelId} onChange={(e) => setGen({ ...gen, gradeLevelId: e.target.value })}>
                <option value="">All grades</option>
                {grades.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
              </select></label>
            <label className="field"><span>Due date</span>
              <input type="date" value={gen.dueDate} onChange={(e) => setGen({ ...gen, dueDate: e.target.value })} /></label>
            <ErrorBox message={gen.error} />
            <div className="form-actions"><button type="button" onClick={() => setGen(null)}>Cancel</button><button className="primary">Generate</button></div>
          </form>
        </Modal>
      )}
    </div>
  );
}
