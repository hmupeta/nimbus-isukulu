import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

const STATE_TEXT = { TRIAL: "Free trial", ACTIVE: "Active", GRACE: "Grace period", SUSPENDED: "Suspended: adding and changing data is paused" };
const FINAL = ["SUCCEEDED", "FAILED", "EXPIRED"];

/** The school pays Nimbus iSukulu: setup fee and each term, by mobile money or card/PayPal. Admin only. */
export default function BillingPage() {
  const [params] = useSearchParams();
  const [b, setB] = useState(null);
  const [error, setError] = useState("");
  const [pay, setPay] = useState(null);     // invoice being paid
  const [attempt, setAttempt] = useState(null);

  const load = () => apiClient.get("/billing").then((r) => setB(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);

  // A returning card or PayPal payment: check its result
  useEffect(() => {
    const id = params.get("attempt");
    if (id) apiClient.get(`/billing/attempts/${id}`).then((r) => setAttempt(r.data)).catch(() => {});
  }, [params]);

  // Keep asking the provider while a payment is waiting
  useEffect(() => {
    if (!attempt || FINAL.includes(attempt.status)) return undefined;
    const t = setInterval(() => {
      apiClient.get(`/billing/attempts/${attempt.id}`).then((r) => {
        setAttempt(r.data);
        if (FINAL.includes(r.data.status)) load();
      }).catch(() => {});
    }, 3000);
    return () => clearInterval(t);
  }, [attempt?.id, attempt?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!b) return <div className="page"><ErrorBox message={error} /></div>;
  const cur = "ZMW";
  const online = b.payOnline;
  const open = b.invoices.filter((i) => i.status === "OPEN");

  return (
    <div className="page">
      <PageHeader title="Subscription & billing" subtitle="What your school pays Nimbus iSukulu. Pay online or by bank or mobile money." />
      <ErrorBox message={error} />
      <div className="stats">
        <StatCard label="Status" value={STATE_TEXT[b.state] || b.state} />
        <StatCard label="Pupils counted" value={b.pupilCount} />
        <StatCard label={`Your band: ${b.band}`} value={money(b.pricePerTerm, cur) + " / term"} />
        <StatCard label="Access paid until" value={b.paidThrough ? fmtDate(b.paidThrough) : `Trial ends ${fmtDate(b.trialEnds)}`} />
      </div>

      {b.state === "SUSPENDED" && <InfoBox tone="warn" message="Your school's subscription has expired. Your records are safe and can still be viewed. Pay the open term invoice below to continue." />}
      {b.state === "GRACE" && <InfoBox tone="warn" message="The term has ended. You have a short grace period before adding and changing data is paused." />}
      {attempt && <AttemptBanner attempt={attempt} onClose={() => setAttempt(null)} />}

      <h2>Invoices from Nimbus iSukulu</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Invoice</th><th>For</th><th>Band</th><th>Amount</th><th>Status</th><th /></tr></thead>
        <tbody>
          {b.invoices.map((i) => (
            <tr key={i.number}>
              <td>{i.number}</td><td>{i.label}</td><td>{i.band} · {i.pupilCount} pupils</td>
              <td>{money(i.amount, cur)}</td><td><Badge status={i.status} /></td>
              <td className="actions-col">
                {i.status === "OPEN" && online.methods.length > 0 && <button className="primary" onClick={() => setPay(i)}>Pay now</button>}
              </td>
            </tr>
          ))}
          {b.invoices.length === 0 && <tr><td colSpan={6} className="muted">No invoices yet. Nimbus iSukulu issues your setup and term invoices.</td></tr>}
        </tbody>
      </table></div>
      {open.length > 0 && online.methods.length === 0 && (
        <InfoBox message="Online payment is not available yet. Pay by mobile money or bank transfer using the details below, quoting the invoice number." />
      )}

      <h2>How to pay by mobile money or bank</h2>
      <div className="card">
        <p>Quote the invoice number (for example {open[0]?.number || "SUB-2027-0001"}) as the reference, then send us the proof of payment.</p>
        <ul className="plain-list">
          {b.payment.momoNumber && <li>MTN MoMo: <strong>{b.payment.momoNumber}</strong> ({b.payment.momoName})</li>}
          {b.payment.bankAccountNo && <li>Bank: {b.payment.bankName}, account {b.payment.bankAccountNo} ({b.payment.bankAccountName}), branch {b.payment.bankBranch}</li>}
        </ul>
      </div>

      {pay && <PayDialog invoice={pay} methods={online.methods} testMode={online.testMode} onClose={() => setPay(null)}
        onStarted={(a) => { setPay(null); setAttempt(a); }} />}
      {attempt && attempt.status === "SUCCEEDED" && <InfoBox tone="success" message="Payment confirmed. Thank you." />}
    </div>
  );
}

function AttemptBanner({ attempt, onClose }) {
  const map = { PENDING: "Waiting for your approval…", SUCCEEDED: `Payment confirmed: ${money(attempt.amount, attempt.currency)} for ${attempt.invoiceNumber}.`,
    FAILED: `Not paid. ${attempt.failureReason || ""}`, EXPIRED: `Timed out. ${attempt.failureReason || "Nothing was charged."}` };
  const tone = attempt.status === "SUCCEEDED" ? "success" : attempt.status === "PENDING" ? "info" : "warn";
  return <div style={{ position: "relative" }}><InfoBox tone={tone} message={map[attempt.status]} /><button className="link" onClick={onClose} style={{ position: "absolute", right: 0, top: 6 }}>Dismiss</button></div>;
}

function PayDialog({ invoice, methods, testMode, onClose, onStarted }) {
  const [method, setMethod] = useState(methods[0]?.id || "");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function start(e) {
    e.preventDefault(); setError(""); setBusy(true);
    try {
      const r = await apiClient.post(`/billing/invoices/${invoice.number}/pay`, { method, phone, email });
      const a = r.data;
      if (a.checkoutUrl && !a.testMode && a.status === "PENDING") { window.location.href = a.checkoutUrl; return; }
      onStarted(a);
    } catch (err) {
      if (err.response?.status === 409 && err.response.data.attempt) onStarted(err.response.data.attempt);
      else setError(errorText(err));
    } finally { setBusy(false); }
  }

  const isCard = method === "STRIPE" || method === "PAYPAL";
  return (
    <Modal title={`Pay ${invoice.number}: ${money(invoice.amount, "ZMW")}`} onClose={onClose}>
      <form className="form" onSubmit={start}>
        {testMode && <InfoBox tone="info" message="Test mode: nothing is charged. You can finish the payment with the simulate buttons." />}
        <div className="field required"><span>How do you want to pay?</span>
          {methods.map((m) => (
            <label key={m.id} className="field check"><input type="radio" name="bmethod" checked={method === m.id} onChange={() => setMethod(m.id)} /><span>{m.label}</span></label>
          ))}
        </div>
        {isCard || method === "PAYPAL" ? (
          <label className="field required"><span>Email for the receipt</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        ) : (
          <label className="field required"><span>Mobile money number</span>
            <input inputMode="tel" placeholder="0977 123 456" value={phone} onChange={(e) => setPhone(e.target.value)} required />
            <small className="muted">We send an approval request to this phone.</small></label>
        )}
        <ErrorBox message={error} />
        <div className="form-actions"><button type="button" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy || !method}>{isCard ? "Continue to secure payment" : "Send payment request"}</button></div>
      </form>
    </Modal>
  );
}
