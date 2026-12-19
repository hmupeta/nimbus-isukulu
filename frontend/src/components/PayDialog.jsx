import { useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, Modal } from "./ui";
import { errorText, money } from "../format";

const OPERATOR = { 96: "MTN_MOMO", 76: "MTN_MOMO", 97: "AIRTEL_MONEY", 77: "AIRTEL_MONEY", 95: "ZAMTEL_MONEY", 75: "ZAMTEL_MONEY" };
const LABEL = { MTN_MOMO: "MTN Mobile Money", AIRTEL_MONEY: "Airtel Money", ZAMTEL_MONEY: "Zamtel Kwacha", CARD: "Card (Visa / Mastercard)" };

function operatorOf(phone) {
  const d = (phone || "").replace(/\D/g, "").replace(/^260/, "0");
  return /^0\d{9}$/.test(d) ? OPERATOR[d.slice(1, 3)] : null;
}

/** A parent pays an invoice online. Money is only shown as received after the provider confirms it. */
export default function PayDialog({ invoice, options, currency, onClose, onPaid }) {
  const [method, setMethod] = useState(options.methods[0]?.id || "");
  const [amount, setAmount] = useState(String(invoice.balance));
  const [phone, setPhone] = useState(localStorage.getItem("lastPayPhone") || "");
  const [email, setEmail] = useState(localStorage.getItem("lastPayEmail") || "");
  const [attempt, setAttempt] = useState(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const paidCalled = useRef(false);

  const detected = method !== "CARD" ? operatorOf(phone) : null;

  async function start(e) {
    e.preventDefault(); setError(""); setNote(""); setBusy(true);
    try {
      const r = await apiClient.post(`/parent/invoices/${invoice.id}/pay`, { method, amount: Number(amount), phone, email });
      if (phone) localStorage.setItem("lastPayPhone", phone);
      if (email) localStorage.setItem("lastPayEmail", email);
      setAttempt(r.data);
    } catch (err) {
      if (err.response?.status === 409 && err.response.data.attempt) { setAttempt(err.response.data.attempt); setNote(err.response.data.detail); }
      else setError(errorText(err));
    } finally { setBusy(false); }
  }

  // while waiting for approval, ask for the answer every few seconds
  useEffect(() => {
    if (!attempt || attempt.status !== "PENDING" || attempt.checkoutUrl) return undefined;
    let stop = false;
    const tick = async () => {
      try { const r = await apiClient.get(`/parent/payments/${attempt.id}`); if (!stop) setAttempt(r.data); } catch { /* try again next time */ }
    };
    const first = setTimeout(tick, 1000);
    const every = setInterval(tick, 3000);
    return () => { stop = true; clearTimeout(first); clearInterval(every); };
  }, [attempt?.id, attempt?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (attempt?.status === "SUCCEEDED" && !paidCalled.current) { paidCalled.current = true; onPaid(); }
  }, [attempt?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  async function simulate(outcome) {
    try { const r = await apiClient.post(`/payments/online/${attempt.id}/simulate`, { outcome }); setAttempt(r.data); }
    catch (err) { setError(errorText(err)); }
  }
  async function cancel() {
    try { const r = await apiClient.post(`/parent/payments/${attempt.id}`); setAttempt(r.data); } catch (err) { setError(errorText(err)); }
  }
  const again = () => { setAttempt(null); setError(""); setNote(""); paidCalled.current = false; };

  const st = attempt?.status;
  return (
    <Modal title="Pay fees online" onClose={onClose}>
      {!attempt && (
        <form className="form" onSubmit={start}>
          <p className="muted">Invoice {invoice.number} · balance {money(invoice.balance, currency)}</p>
          <div className="field required"><span>How do you want to pay?</span>
            {options.methods.map((m) => (
              <label key={m.id} className="field check"><input type="radio" name="method" checked={method === m.id} onChange={() => setMethod(m.id)} /><span>{m.label}</span></label>
            ))}
          </div>
          <label className="field required"><span>Amount to pay</span>
            <input type="number" step="0.01" min="0" value={amount} readOnly={!options.allowPartial} onChange={(e) => setAmount(e.target.value)} required />
            {!options.allowPartial && <small className="muted">This school takes the full balance in one payment.</small>}
          </label>
          {method !== "CARD" ? (
            <label className="field required"><span>Mobile money number</span>
              <input inputMode="tel" placeholder="0977 123 456" value={phone} onChange={(e) => setPhone(e.target.value)} required />
              {detected && detected !== method && <small className="text-red">This looks like a {LABEL[detected]} number, so we will use {LABEL[detected]}.</small>}
              <small className="muted">The number that will receive the approval request.</small>
            </label>
          ) : (
            <label className="field required"><span>Email for the receipt</span>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          )}
          <ErrorBox message={error} />
          <div className="form-actions">
            <button type="button" onClick={onClose}>Cancel</button>
            <button className="primary" disabled={busy || !method}>{method === "CARD" ? "Continue to card payment" : "Send payment request"}</button>
          </div>
        </form>
      )}

      {attempt && st === "PENDING" && attempt.checkoutUrl && (
        <div className="form">
          <p>You will go to a secure page to enter your card details. When you finish, come back here: your payment is recorded as soon as it is confirmed.</p>
          <div className="form-actions"><button onClick={cancel}>Cancel</button>
            <button className="primary" onClick={() => { window.location.href = attempt.checkoutUrl; }}>Go to the card page</button></div>
        </div>
      )}

      {attempt && st === "PENDING" && !attempt.checkoutUrl && (
        <div className="form">
          <InfoBox message={note} tone="warn" />
          <h3>Waiting for your approval</h3>
          <p>We sent a payment request of <strong>{money(attempt.amount, attempt.currency)}</strong> to <strong>{attempt.msisdn}</strong> ({LABEL[attempt.method]}). Approve it on your phone and enter your PIN. This page updates by itself.</p>
          {attempt.note && <p className="muted small">{attempt.note}</p>}
          {attempt.testMode && (
            <div className="alert alert-info"><strong>Test mode.</strong> No real money moves. Finish this payment by hand:
              <div className="form-actions" style={{ justifyContent: "flex-start" }}>
                <button onClick={() => simulate("success")}>Simulate: approve</button>
                <button onClick={() => simulate("fail")}>Simulate: decline</button>
              </div></div>
          )}
          <ErrorBox message={error} />
          <div className="form-actions"><button onClick={cancel}>Cancel this request</button></div>
        </div>
      )}

      {attempt && st === "SUCCEEDED" && (
        <div className="form">
          <h3 className="text-green">Payment received</h3>
          <p>Thank you. We received <strong>{money(attempt.amount, attempt.currency)}</strong> for invoice {attempt.invoiceNumber}.</p>
          <p className="muted small">Reference: {attempt.providerRef || attempt.reference}</p>
          {attempt.testMode && <p className="muted small">Test mode: this was a simulated payment.</p>}
          <div className="form-actions"><button className="primary" onClick={onClose}>Done</button></div>
        </div>
      )}

      {attempt && (st === "FAILED" || st === "EXPIRED") && (
        <div className="form">
          <h3 className="text-red">{st === "FAILED" ? "The payment did not go through" : "The request timed out"}</h3>
          <p>{attempt.failureReason || "The payment was not completed."}</p>
          <p className="muted small">{st === "EXPIRED" ? "If money left your account it will still be recorded when it is confirmed. Otherwise you can try again." : "Nothing was charged. You can try again."}</p>
          <div className="form-actions"><button onClick={onClose}>Close</button><button className="primary" onClick={again}>Try again</button></div>
        </div>
      )}
    </Modal>
  );
}
