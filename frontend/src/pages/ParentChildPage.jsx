import WellbeingTab from "./WellbeingTab";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, fmtDate, money } from "../format";
import PayDialog from "../components/PayDialog";
import { download } from "../download";
import { METHODS } from "./InvoiceDetailPage";

/** Parent: one child's fees and approved results. */
export default function ParentChildPage({ me }) {
  const { id } = useParams();
  const [tab, setTab] = useState("fees");
  const [child, setChild] = useState(null);
  const [invoices, setInvoices] = useState([]);
  const [results, setResults] = useState([]);
  const [settings, setSettings] = useState(null);
  const [options, setOptions] = useState(null);
  const [paying, setPaying] = useState(null);
  const [error, setError] = useState("");

  const loadMoney = () => {
    apiClient.get("/parent/children").then((r) => setChild(r.data.find((k) => k.id === id) || null));
    apiClient.get(`/parent/children/${id}/invoices`).then((r) => setInvoices(r.data)).catch((e) => setError(errorText(e)));
  };

  useEffect(() => {
    loadMoney();
    apiClient.get("/parent/payment-options").then((r) => setOptions(r.data)).catch(() => {});
    apiClient.get(`/parent/children/${id}/results`).then((r) => setResults(r.data)).catch((e) => setError(errorText(e)));
    apiClient.get("/settings").then((r) => setSettings(r.data)).catch(() => {});
  }, [id]);

  return (
    <div className="page">
      <PageHeader title={child?.name || "My child"} subtitle={child ? `${child.className || "No class"} · ${child.admissionNo}` : ""}>
        <Link className="btn" to="/">Back</Link>
      </PageHeader>
      <ErrorBox message={error} />
      <div className="tabs">
        <button className={tab === "fees" ? "active" : ""} onClick={() => setTab("fees")}>Fees</button>
        <button className={tab === "results" ? "active" : ""} onClick={() => setTab("results")}>Results</button>
        <button className={tab === "wellbeing" ? "active" : ""} onClick={() => setTab("wellbeing")}>Attendance & conduct</button>
      </div>

      {tab === "fees" && (
        <>
          {settings?.paymentInstructions && (
            <div className="alert alert-info"><strong>How to pay.</strong> {settings.paymentInstructions}
              {settings.contactPhone && <> Questions? Call {settings.contactPhone}.</>}</div>
          )}
          {invoices.length === 0 && <p className="muted">No invoices have been issued yet.</p>}
          {invoices.map((inv) => (
            <div key={inv.id} className="card spaced">
              <div className="card-head">
                <h3>{inv.termName} · {inv.number}</h3>
                <span>{options?.enabled && inv.balance > 0 && <button className="primary" onClick={() => setPaying(inv)}>Pay now</button>} <Badge status={inv.status} /></span>
              </div>
              <table className="data-table plain"><tbody>
                {inv.lines.map((l) => <tr key={l.id}><td>{l.description}</td><td className="num">{money(l.amount, me.currency)}</td></tr>)}
                <tr className="total-row"><td>Total</td><td className="num">{money(inv.total, me.currency)}</td></tr>
                <tr><td>Paid</td><td className="num">{money(inv.paid, me.currency)}</td></tr>
                <tr className="total-row"><td>Balance due{inv.dueDate ? ` by ${fmtDate(inv.dueDate)}` : ""}</td><td className="num">{money(inv.balance, me.currency)}</td></tr>
              </tbody></table>
              {inv.payments.length > 0 && (
                <>
                  <h4>Payments received</h4>
                  <ul className="plain-list">{inv.payments.map((p) => <li key={p.id}>{fmtDate(p.receivedOn)} · {METHODS[p.method]} · {money(p.amount, me.currency)}{p.reference ? ` · ref ${p.reference}` : ""}</li>)}</ul>
                </>
              )}
            </div>
          ))}
        </>
      )}

      {paying && options && (
        <PayDialog invoice={paying} options={options} currency={me.currency} onClose={() => { setPaying(null); loadMoney(); }} onPaid={loadMoney} />
      )}

      {tab === "wellbeing" && <WellbeingTab childId={id} />}
      {tab === "results" && (
        <>
          {results.length === 0 && <InfoBox message="No results have been released yet. They appear here once the headmaster approves them." />}
          {results.map((g) => (
            <div key={g.termId} className="card spaced">
              <div className="card-head"><h3>{g.termName}</h3><span className="muted">Average {g.average}</span>
                <button onClick={() => download(`/report-cards/student/${id}`, { termId: g.termId }, `report-card-${child?.admissionNo || "child"}-${g.termName}.pdf`).catch((e) => setError(errorText(e)))}>Download report card (PDF)</button></div>
              <table className="data-table plain">
                <thead><tr><th>Subject</th><th>Score</th><th>Grade</th><th>Teacher's comment</th></tr></thead>
                <tbody>{g.rows.map((r) => <tr key={r.subject}><td>{r.subject}</td><td>{r.score}</td><td><strong>{r.grade || "—"}</strong></td><td>{r.comment || "—"}</td></tr>)}</tbody>
              </table>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
