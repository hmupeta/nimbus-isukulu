import { useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import ProvidersSetup from "./ProvidersSetup";
import { download } from "../download";
import { errorText, money } from "../format";

const METHOD = { MTN_MOMO: "MTN", AIRTEL_MONEY: "Airtel", ZAMTEL_MONEY: "Zamtel", CARD: "Card" };
const when = (d) => (d ? new Date(d).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

function Payments({ me }) {
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const req = useRef(0);
  const staff = ["ADMIN", "FINANCE"].includes(me.role);
  const load = () => {
    const id = ++req.current;
    apiClient.get("/payments/online", { params: { status: status || undefined, search: search || undefined } })
      .then((r) => { if (id === req.current) { setData(r.data); setError(""); } })
      .catch((e) => { if (id === req.current) setError(errorText(e)); });
  };
  useEffect(() => { load(); }, [status, search]); // eslint-disable-line react-hooks/exhaustive-deps
  const act = async (fn) => { try { await fn(); load(); } catch (e) { setError(errorText(e)); } };
  const counts = data?.counts || {};
  return (
    <>
      <p className="muted">Every online payment attempt. A payment appears in the student's invoice only after the provider confirms it.</p>
      <div className="filters">
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {["PENDING", "SUCCEEDED", "FAILED", "EXPIRED"].map((s) => <option key={s} value={s}>{({ PENDING: "Waiting", SUCCEEDED: "Paid", FAILED: "Failed", EXPIRED: "Timed out" })[s]} ({counts[s] || 0})</option>)}
        </select>
        <input placeholder="Search student, invoice, reference, number…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button onClick={load}>Refresh</button>
        {staff && <button onClick={() => download("/payments/online/export", {}, "online-payments.csv").catch((e) => setError(errorText(e)))}>Export CSV</button>}
      </div>
      <ErrorBox message={error} />
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>When</th><th>Student · invoice</th><th>Method</th><th>Amount</th><th>Status</th><th>Reference</th><th /></tr></thead>
        <tbody>
          {data?.attempts.map((a) => (
            <tr key={a.id}>
              <td>{when(a.createdAt)}</td>
              <td>{a.studentName}<div className="muted small">{a.invoiceNumber}</div></td>
              <td>{METHOD[a.method]}<div className="muted small">{a.msisdn || "—"}</div></td>
              <td>{money(a.amount, a.currency)}</td>
              <td><Badge status={a.status} />{a.testMode && <div className="muted small">test</div>}</td>
              <td className="small">{a.providerRef || a.reference}
                {a.failureReason && a.status !== "SUCCEEDED" && <div className="text-red">{a.failureReason}</div>}
                {a.note && <div className="text-red">{a.note}</div>}</td>
              <td className="actions-col">
                {staff && ["PENDING", "EXPIRED"].includes(a.status) && <button className="link" onClick={() => act(() => apiClient.post(`/payments/online/${a.id}/check`))}>Check now</button>}
                {staff && a.testMode && ["PENDING", "EXPIRED"].includes(a.status) && <>
                  <button className="link" onClick={() => act(() => apiClient.post(`/payments/online/${a.id}/simulate`, { outcome: "success" }))}>Simulate approve</button>
                  <button className="link danger-link" onClick={() => act(() => apiClient.post(`/payments/online/${a.id}/simulate`, { outcome: "fail" }))}>Simulate decline</button></>}
              </td>
            </tr>
          ))}
          {data && data.attempts.length === 0 && <tr><td colSpan={7} className="muted">No online payments yet.</td></tr>}
        </tbody>
      </table></div>
    </>
  );
}

function Setup() {
  const [v, setV] = useState(null);
  const [form, setForm] = useState({ apiKey: "", webhookSecret: "", rotate: false });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => { apiClient.get("/payments/settings").then((r) => setV(r.data)).catch((e) => setError(errorText(e))); }, []);
  if (!v) return <ErrorBox message={error} />;
  const set = (k, val) => setV({ ...v, [k]: val });
  async function save(e) {
    e.preventDefault(); setError(""); setMessage("");
    try {
      const r = await apiClient.put("/payments/settings", { mode: v.mode, lipilaEnv: v.lipilaEnv, publicBaseUrl: v.publicBaseUrl, enabled: v.enabled,
        minPayment: v.minPayment, allowPartial: v.allowPartial, apiKey: form.apiKey, webhookSecret: form.webhookSecret, rotateWebhookToken: form.rotate });
      setV(r.data); setForm({ apiKey: "", webhookSecret: "", rotate: false }); setMessage("Settings saved.");
    } catch (err) { setError(errorText(err)); }
  }
  const modes = [["OFF", "Off", "Parents see the school's “how to pay” instructions only."],
    ["TEST", "Test", "Parents can pay, but it is a simulation: no real money moves. Use it to rehearse and train staff."],
    ["LIVE", "Live", "Real payments through the provider. Needs the provider details below."]];
  return (
    <form onSubmit={save} className="form" style={{ maxWidth: 720 }}>
      <InfoBox message="Payments are confirmed by the background worker as well as by the parent's screen. Keep it running:  & $py manage.py send_notifications  (on a server it runs as a service)." />
      <div className="card spaced"><h3>Mode</h3>
        {modes.map(([val, label, help]) => (
          <label key={val} className="field check" style={{ alignItems: "flex-start" }}>
            <input type="radio" name="pmode" checked={v.mode === val} onChange={() => set("mode", val)} /><span><strong>{label}.</strong> {help}</span></label>
        ))}
      </div>
      <div className="card spaced form"><h3>Payment provider: Lipila</h3>
        <p className="muted">Lipila collects MTN, Airtel and Zamtel mobile money (and cards) for the school. Create the account on Lipila's website, then paste the details they give you.</p>
        <label className="field"><span>Keys are for</span>
          <select value={v.lipilaEnv} onChange={(e) => set("lipilaEnv", e.target.value)}><option value="SANDBOX">Sandbox (testing, no real money)</option><option value="LIVE">Live (real money)</option></select></label>
        <label className="field"><span>API key</span>
          <input type="password" autoComplete="off" value={form.apiKey} placeholder={v.hasApiKey ? "Saved. Leave blank to keep it" : ""} onChange={(e) => setForm({ ...form, apiKey: e.target.value })} /></label>
        <label className="field"><span>Callback secret (optional)</span>
          <input type="password" autoComplete="off" value={form.webhookSecret} placeholder={v.hasWebhookSecret ? "Saved. Leave blank to keep it" : ""} onChange={(e) => setForm({ ...form, webhookSecret: e.target.value })} />
          <small className="muted">Lets us check Lipila's signature on callbacks. Without it, every callback is still double-checked with Lipila.</small></label>
        <label className="field"><span>This system's public website address</span>
          <input value={v.publicBaseUrl} placeholder="https://school.example.com" onChange={(e) => set("publicBaseUrl", e.target.value)} />
          <small className="muted">Optional. Lets Lipila tell us the moment a payment completes. Without it, payments are confirmed within about a minute by the background worker.</small></label>
        {v.callbackUrl && <label className="field"><span>Callback address sent to Lipila with every payment</span><input readOnly value={v.callbackUrl} /></label>}
        <label className="field check"><input type="checkbox" checked={form.rotate} onChange={(e) => setForm({ ...form, rotate: e.target.checked })} /><span>Make a new secret callback address when I save</span></label>
      </div>
      <h3 style={{ marginTop: 24 }}>Connections</h3>
      <ProvidersSetup />
      <div className="card spaced"><h3>What parents can use</h3>
        {[["mtn", "MTN Mobile Money"], ["airtel", "Airtel Money"], ["zamtel", "Zamtel Kwacha"], ["card", "Card (Visa / Mastercard). Switch on only after testing it in Lipila's sandbox"]].map(([k, l]) => (
          <label key={k} className="field check"><input type="checkbox" checked={!!v.enabled[k]} onChange={(e) => setV({ ...v, enabled: { ...v.enabled, [k]: e.target.checked } })} /><span>{l}</span></label>
        ))}
        <label className="field"><span>Smallest payment</span><input type="number" step="0.01" value={v.minPayment} onChange={(e) => set("minPayment", e.target.value)} /></label>
        <label className="field check"><input type="checkbox" checked={v.allowPartial} onChange={(e) => set("allowPartial", e.target.checked)} /><span>Parents may pay part of a balance</span></label>
      </div>
      <ErrorBox message={error} /><InfoBox tone="success" message={message} />
      <div className="form-actions"><button className="primary">Save settings</button></div>
    </form>
  );
}

export default function OnlinePaymentsPage({ me }) {
  const admin = me.role === "ADMIN";
  const [tab, setTab] = useState("payments");
  return (
    <div className="page">
      <PageHeader title="Online payments" subtitle="Mobile money and card payments from parents." />
      <div className="tabs">
        <button className={tab === "payments" ? "active" : ""} onClick={() => setTab("payments")}>Payments</button>
        {admin && <button className={tab === "setup" ? "active" : ""} onClick={() => setTab("setup")}>Setup</button>}
      </div>
      {tab === "payments" && <Payments me={me} />}
      {tab === "setup" && admin && <Setup />}
    </div>
  );
}
