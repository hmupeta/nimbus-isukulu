import Icon, { IconAction } from "../components/Icon";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, Modal, PageHeader } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

export const METHODS = { CASH: "Cash", BANK_TRANSFER: "Bank transfer", MTN_MOMO: "MTN Mobile Money", AIRTEL_MONEY: "Airtel Money",
  ZAMTEL_MONEY: "Zamtel Kwacha", CARD: "Card", OTHER: "Other" };

export default function InvoiceDetailPage({ me }) {
  const { id } = useParams();
  const canWrite = ["ADMIN", "FINANCE"].includes(me.role);
  const [inv, setInv] = useState(null);
  const [error, setError] = useState("");
  const [pay, setPay] = useState({ amount: "", method: "CASH", reference: "", receivedOn: "" });
  const [school, setSchool] = useState({});
  useEffect(() => { apiClient.get("/me").then((r) => setSchool(r.data)).catch(() => {}); }, []);
  const printReceipt = (p) => {
    const w = window.open("", "_blank", "width=720,height=860");
    if (!w) return;
    const esc = (x) => String(x ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]));
    w.document.write(`<html><head><title>Receipt</title><style>body{font-family:Arial,sans-serif;padding:32px;color:#0f172a}.head{display:flex;gap:16px;align-items:center;border-bottom:2px solid #e2e8f0;padding-bottom:14px}.head img{height:70px}h1{margin:0;font-size:22px}table{width:100%;border-collapse:collapse;margin-top:18px}td{padding:8px 4px;border-bottom:1px solid #e2e8f0}td.k{color:#64748b;width:38%}.amt{font-size:26px;font-weight:700;margin-top:18px}</style></head><body>` +
      `<div class="head">${school.schoolLogo ? `<img src="${school.schoolLogo}">` : ""}<div><h1>${esc(school.schoolName)}</h1><div>Official receipt</div></div></div>` +
      `<table><tr><td class="k">Receipt no.</td><td>${esc(p.id?.slice(0, 8).toUpperCase())}</td></tr>` +
      `<tr><td class="k">Student</td><td>${esc(inv.studentName)}</td></tr>` +
      `<tr><td class="k">Invoice</td><td>${esc(inv.number)}</td></tr>` +
      `<tr><td class="k">Date received</td><td>${esc(p.receivedOn)}</td></tr>` +
      `<tr><td class="k">Method</td><td>${esc(METHODS[p.method] || p.method)}</td></tr>` +
      `<tr><td class="k">Reference</td><td>${esc(p.reference || "—")}</td></tr></table>` +
      `<div class="amt">Amount received: ${esc(p.amount)}</div></body></html>`);
    w.document.close(); w.focus(); w.print();
  };
  const [voiding, setVoiding] = useState(null);

  const load = () => apiClient.get(`/invoices/${id}`).then((r) => setInv(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function record(e) {
    e.preventDefault(); setError("");
    try {
      const r = await apiClient.post(`/invoices/${id}/payments`, { ...pay, amount: Number(pay.amount), receivedOn: pay.receivedOn || null });
      setInv(r.data); setPay({ amount: "", method: "CASH", reference: "", receivedOn: "" });
    } catch (err) { setError(errorText(err)); }
  }
  async function doVoid() {
    try { const r = await apiClient.post(`/payments/${voiding.id}/void`, { reason: voiding.reason }); setInv(r.data); setVoiding(null); }
    catch (err) { setError(errorText(err)); setVoiding(null); }
  }

  if (!inv) return <div className="page"><ErrorBox message={error} /></div>;
  const c = me.currency;
  return (
    <div className="page">
      <PageHeader title={`Invoice ${inv.number}`} subtitle={`${inv.studentName} · ${inv.className || "no class"} · ${inv.termName}`}>
        <Link className="btn" to="/invoices">Back to invoices</Link>
      </PageHeader>
      <div className="stats">
        <div className="stat"><div className="stat-value">{money(inv.total, c)}</div><div className="stat-label">Total</div></div>
        <div className="stat"><div className="stat-value">{money(inv.paid, c)}</div><div className="stat-label">Paid</div></div>
        <div className="stat"><div className="stat-value">{money(inv.balance, c)}</div><div className="stat-label">Balance</div></div>
        <div className="stat"><div className="stat-value"><Badge status={inv.status} /></div><div className="stat-label">Status · due {fmtDate(inv.dueDate)}</div></div>
      </div>
      <ErrorBox message={error} />

      <div className="doc-head">{school.schoolLogo && <img src={school.schoolLogo} alt="" />}<div><strong>{school.schoolName}</strong><div className="muted small">Invoice {inv.number || ""} · {inv.studentName}</div></div></div>
      <div className="card-head no-print"><h2 style={{ margin: 0 }}>What is charged</h2><button onClick={() => window.print()}><Icon name="download" size={16} /> Print invoice</button></div>
      <div className="charges">
        {["MANDATORY", "OPTIONAL"].map((k) => (
          <div key={k} className="table-wrap"><table className="data-table">
            <thead><tr><th>{k === "MANDATORY" ? "Mandatory fees" : "Optional services"}</th><th className="num">Amount</th></tr></thead>
            <tbody>{inv.lines.filter((l) => (l.kind || "MANDATORY") === k).map((l) => <tr key={l.id}><td>{l.description}</td><td className="num">{money(l.amount, c)}</td></tr>)}
              {inv.lines.filter((l) => (l.kind || "MANDATORY") === k).length === 0 && <tr><td colSpan={2} className="muted">None</td></tr>}
              <tr className="total-row"><td>Subtotal</td><td className="num">{money(k === "MANDATORY" ? inv.mandatoryTotal : inv.optionalTotal, c)}</td></tr>
            </tbody></table></div>
        ))}
      </div>
      <p className="muted small"><strong>Total for the term: {money(inv.total, c)}.</strong></p>

      <h2>Payments</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Date</th><th>Method</th><th>Reference</th><th>Amount</th><th /></tr></thead>
        <tbody>
          {inv.payments.map((p) => (
            <tr key={p.id} className={p.isVoid ? "void" : ""}>
              <td>{fmtDate(p.receivedOn)}</td><td>{METHODS[p.method]}</td><td>{p.reference || "—"} <button className="link" onClick={() => printReceipt(p)}>Receipt</button></td>
              <td className="num">{money(p.amount, c)}</td>
              <td className="actions-col">{p.isVoid ? <span className="muted">Voided: {p.voidReason}</span>
                : canWrite && <IconAction icon="ban" label="Void payment" tone="danger" onClick={() => setVoiding({ id: p.id, reason: "" })} />}</td>
            </tr>
          ))}
          {inv.payments.length === 0 && <tr><td colSpan={5} className="muted">No payments yet.</td></tr>}
        </tbody>
      </table></div>

      {canWrite && inv.balance > 0 && (
        <form className="card form inline-form" onSubmit={record}>
          <h3>Record a payment</h3>
          <label className="field required"><span>Amount</span><input type="number" step="0.01" required value={pay.amount} onChange={(e) => setPay({ ...pay, amount: e.target.value })} /></label>
          <label className="field required"><span>Method</span>
            <select value={pay.method} onChange={(e) => setPay({ ...pay, method: e.target.value })}>
              {Object.entries(METHODS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select></label>
          <label className="field"><span>Reference</span><input value={pay.reference} onChange={(e) => setPay({ ...pay, reference: e.target.value })} /></label>
          <label className="field"><span>Date received</span><input type="date" value={pay.receivedOn} onChange={(e) => setPay({ ...pay, receivedOn: e.target.value })} /></label>
          <div className="form-actions"><button className="primary">Record payment</button></div>
        </form>
      )}

      {voiding && (
        <Modal title="Void this payment" onClose={() => setVoiding(null)}>
          <p className="muted">Payments are never deleted. A voided payment stays on record with your reason.</p>
          <label className="field required"><span>Reason</span><input value={voiding.reason} onChange={(e) => setVoiding({ ...voiding, reason: e.target.value })} /></label>
          <div className="form-actions"><button onClick={() => setVoiding(null)}>Cancel</button>
            <button className="primary" disabled={!voiding.reason.trim()} onClick={doVoid}>Void payment</button></div>
        </Modal>
      )}
    </div>
  );
}
