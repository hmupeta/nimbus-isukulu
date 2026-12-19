import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, money } from "../format";

/** Where a parent lands after the card page. Polls until the provider has confirmed. */
export function PayReturnPage() {
  const [params] = useSearchParams();
  const id = params.get("attempt");
  const [a, setA] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!id) return undefined;
    let stop = false;
    const tick = () => apiClient.get(`/parent/payments/${id}`).then((r) => { if (!stop) setA(r.data); }).catch((e) => { if (!stop) setError(errorText(e)); });
    tick();
    const t = setInterval(() => { if (!a || a.status === "PENDING") tick(); }, 3000);
    return () => { stop = true; clearInterval(t); };
  }, [id, a?.status]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="page">
      <PageHeader title="Your payment" />
      <ErrorBox message={error} />
      {!a && !error && <p className="muted">Checking your payment…</p>}
      {a?.status === "PENDING" && <InfoBox message="We are waiting for the payment to be confirmed. This page updates by itself." />}
      {a?.status === "SUCCEEDED" && <InfoBox tone="success" message={`Payment received: ${money(a.amount, a.currency)} for invoice ${a.invoiceNumber}. Thank you.`} />}
      {(a?.status === "FAILED" || a?.status === "EXPIRED") && <ErrorBox message={`The payment did not go through. ${a.failureReason || ""}`} />}
      <p><Link className="btn" to="/">Back to my children</Link></p>
    </div>
  );
}

/** TEST MODE ONLY: stands in for the bank's card page so the whole card journey can be rehearsed. */
export function SimulatedCheckoutPage() {
  const { id } = useParams();
  const [a, setA] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get(`/parent/payments/${id}`).then((r) => setA(r.data)).catch((e) => setError(errorText(e))); }, [id]);
  async function finish(outcome) {
    try { await apiClient.post(`/payments/online/${id}/simulate`, { outcome }); window.location.href = `/pay/return?attempt=${id}`; }
    catch (e) { setError(errorText(e)); }
  }
  return (
    <div className="page">
      <PageHeader title="Simulated card payment" subtitle="Test mode: no real card is used and no money moves." />
      <ErrorBox message={error} />
      {a && (
        <div className="card" style={{ maxWidth: 420 }}>
          <p>Pay <strong>{money(a.amount, a.currency)}</strong> for invoice {a.invoiceNumber}?</p>
          <div className="form-actions">
            <button onClick={() => finish("fail")}>Cancel (decline)</button>
            <button className="primary" onClick={() => finish("success")}>Pay (approve)</button>
          </div>
        </div>
      )}
    </div>
  );
}
