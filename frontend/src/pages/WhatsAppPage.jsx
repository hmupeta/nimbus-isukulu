import { ActionButton } from "../components/Icon";
import { useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

const KIND = { RESULTS_RELEASED: "Results released", INVOICE_ISSUED: "Invoice issued", PAYMENT_RECEIVED: "Payment received", FEE_REMINDER: "Fee reminder", TEST: "Test" };
const when = (d) => (d ? new Date(d).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

function Messages({ me }) {
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const req = useRef(0);
  const canRetry = ["ADMIN", "FINANCE"].includes(me.role);

  const load = () => {
    const id = ++req.current;
    apiClient.get("/whatsapp/messages", { params: { status: status || undefined, search: search || undefined } })
      .then((r) => { if (id === req.current) { setData(r.data); setError(""); } })
      .catch((e) => { if (id === req.current) setError(errorText(e)); });
  };
  useEffect(() => { load(); }, [status, search]); // eslint-disable-line react-hooks/exhaustive-deps

  async function retry(id) {
    try { await apiClient.post(`/whatsapp/messages/${id}/retry`); load(); } catch (e) { setError(errorText(e)); }
  }
  const counts = data?.counts || {};
  return (
    <>
      <p className="muted">Every message the system has prepared for parents. “Queued” messages go out when the message sender is running.</p>
      <div className="filters">
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {["QUEUED", "SENT", "DELIVERED", "READ", "FAILED", "SKIPPED"].map((s) => <option key={s} value={s}>{s[0] + s.slice(1).toLowerCase()} ({counts[s] || 0})</option>)}
        </select>
        <input placeholder="Search parent, student, number…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button onClick={load}>Refresh</button>
      </div>
      <ErrorBox message={error} />
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>When</th><th>To</th><th>About</th><th>Message</th><th>Status</th><th /></tr></thead>
        <tbody>
          {data?.messages.map((m) => (
            <tr key={m.id}>
              <td>{when(m.createdAt)}</td>
              <td>{m.guardianName}<div className="muted small">{m.toPhone || "no number"}</div></td>
              <td>{KIND[m.kind]}{m.studentName && <div className="muted small">{m.studentName}</div>}</td>
              <td style={{ maxWidth: 360 }}>{m.preview}{m.error && <div className="small text-red">{m.error}</div>}</td>
              <td><Badge status={m.status} />{m.attempts > 0 && m.status !== "SENT" && <div className="muted small">{m.attempts} attempt(s)</div>}</td>
              <td className="actions-col">{canRetry && m.status === "FAILED" && <ActionButton icon="refresh" label="Retry" onClick={() => retry(m.id)} />}</td>
            </tr>
          ))}
          {data && data.messages.length === 0 && <tr><td colSpan={6} className="muted">No messages yet. They appear here when results are released, invoices are issued or payments are recorded.</td></tr>}
        </tbody>
      </table></div>
    </>
  );
}

function Setup() {
  const [v, setV] = useState(null);
  const [form, setForm] = useState({ accessToken: "", appSecret: "", rotate: false });
  const [phone, setPhone] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const load = () => apiClient.get("/whatsapp/settings").then((r) => setV(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  if (!v) return <ErrorBox message={error} />;
  const set = (k, val) => setV({ ...v, [k]: val });

  async function save(e) {
    e.preventDefault(); setError(""); setMessage("");
    try {
      const r = await apiClient.put("/whatsapp/settings", {
        mode: v.mode, phoneNumberId: v.phoneNumberId, defaultCountryCode: v.defaultCountryCode, language: v.language,
        templates: v.templates, enabled: v.enabled, accessToken: form.accessToken, appSecret: form.appSecret, rotateVerifyToken: form.rotate,
      });
      setV(r.data); setForm({ accessToken: "", appSecret: "", rotate: false }); setMessage("Settings saved.");
    } catch (err) { setError(errorText(err)); }
  }
  async function sendTest() {
    setError(""); setMessage("");
    try { await apiClient.post("/whatsapp/test", { phone }); setMessage("Test message queued. See it under Messages."); setPhone(""); }
    catch (err) { setError(errorText(err)); }
  }
  const modes = [["OFF", "Off", "No messages are prepared."], ["TEST", "Test", "Messages are prepared and shown under Messages, but nothing is sent. Use this to see what parents would receive."],
    ["LIVE", "Live", "Messages are sent to parents through WhatsApp. Needs the details below."]];
  const events = [["results", "Results are released"], ["invoice", "An invoice is issued"], ["payment", "A payment is received"], ["reminder", "Fee reminders (sent by the bursar)"]];
  return (
    <form onSubmit={save} className="form" style={{ maxWidth: 720 }}>
      <InfoBox message="Messages are sent by the message sender, a second window running:  & $py manage.py send_notifications  (on a server it runs as a service)." />
      <div className="card spaced">
        <h3>Mode</h3>
        {modes.map(([val, label, help]) => (
          <label key={val} className="field check" style={{ alignItems: "flex-start" }}>
            <input type="radio" name="mode" checked={v.mode === val} onChange={() => set("mode", val)} />
            <span><strong>{label}.</strong> {help}</span>
          </label>
        ))}
      </div>
      <div className="card spaced form">
        <h3>WhatsApp account (from the Meta developer dashboard)</h3>
        <label className="field"><span>Phone number ID</span><input value={v.phoneNumberId} onChange={(e) => set("phoneNumberId", e.target.value)} />
          <small className="muted">Digits only. Not the phone number itself.</small></label>
        <label className="field"><span>Access token</span>
          <input type="password" autoComplete="off" value={form.accessToken} placeholder={v.hasAccessToken ? "Saved. Leave blank to keep it" : ""} onChange={(e) => setForm({ ...form, accessToken: e.target.value })} /></label>
        <label className="field"><span>App secret (for delivery receipts)</span>
          <input type="password" autoComplete="off" value={form.appSecret} placeholder={v.hasAppSecret ? "Saved. Leave blank to keep it" : ""} onChange={(e) => setForm({ ...form, appSecret: e.target.value })} /></label>
        <label className="field"><span>Default country code</span><input value={v.defaultCountryCode} onChange={(e) => set("defaultCountryCode", e.target.value)} />
          <small className="muted">Used for numbers written with a leading 0. Zambia is 260.</small></label>
        <label className="field"><span>Template language</span><input value={v.language} onChange={(e) => set("language", e.target.value)} /></label>
      </div>
      <div className="card spaced form">
        <h3>Template names (as approved by Meta)</h3>
        {[["results", "results released"], ["invoice", "invoice issued"], ["payment", "payment received"], ["reminder", "fee reminder"]].map(([k, l]) => (
          <label key={k} className="field"><span>Template: {l}</span>
            <input value={v.templates[k]} onChange={(e) => setV({ ...v, templates: { ...v.templates, [k]: e.target.value } })} /></label>
        ))}
        <small className="muted">The wording to register is under the Templates tab.</small>
      </div>
      <div className="card spaced">
        <h3>Send a message when…</h3>
        {events.map(([k, l]) => (
          <label key={k} className="field check"><input type="checkbox" checked={!!v.enabled[k]} onChange={(e) => setV({ ...v, enabled: { ...v.enabled, [k]: e.target.checked } })} /><span>{l}</span></label>
        ))}
      </div>
      <div className="card spaced form">
        <h3>Delivery receipts (optional)</h3>
        <p className="muted">In Meta's dashboard, under WhatsApp > Configuration, set these. The address must be a public https address, so this works on a real server, not on localhost.</p>
        <label className="field"><span>Callback URL</span><input readOnly value={`${window.location.origin}${v.webhookPath}`} /></label>
        <label className="field"><span>Verify token</span><input readOnly value={v.verifyToken} /></label>
        <label className="field check"><input type="checkbox" checked={form.rotate} onChange={(e) => setForm({ ...form, rotate: e.target.checked })} /><span>Generate a new verify token when I save</span></label>
      </div>
      <ErrorBox message={error} /><InfoBox tone="success" message={message} />
      <div className="form-actions"><button className="primary">Save settings</button></div>
      <div className="card form">
        <h3>Try it</h3>
        <label className="field"><span>Send a test message to</span><input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="0977 123 456" /></label>
        <div className="form-actions"><button type="button" disabled={!phone.trim()} onClick={sendTest}>Send test message</button></div>
      </div>
    </form>
  );
}

function Templates() {
  const [list, setList] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get("/whatsapp/templates").then((r) => setList(r.data)).catch((e) => setError(errorText(e))); }, []);
  return (
    <>
      <InfoBox message="WhatsApp only lets a business start a conversation with a pre-approved template. In Meta's WhatsApp Manager create each template below: Category Utility, the language shown, the exact text, and the name shown. Approval can take from minutes to days." />
      <ErrorBox message={error} />
      {list.map((t) => (
        <div key={t.kind} className="card spaced">
          <div className="card-head"><h3>{t.label}</h3><button onClick={() => navigator.clipboard?.writeText(t.text)}>Copy text</button></div>
          <p className="muted small">Name: <code>{t.name}</code> · Language: <code>{t.language}</code> · Category: Utility</p>
          <pre className="template-text">{t.text}</pre>
          <ol className="steps small">{t.variables.map((x, i) => <li key={x}>{`{{${i + 1}}}`} is the {x.toLowerCase()}</li>)}</ol>
        </div>
      ))}
    </>
  );
}

export default function WhatsAppPage({ me }) {
  const admin = me.role === "ADMIN";
  const [tab, setTab] = useState("messages");
  return (
    <div className="page">
      <PageHeader title={admin ? "WhatsApp" : "WhatsApp messages"} subtitle="Messages to parents about results, invoices and payments." />
      <div className="tabs">
        <button className={tab === "messages" ? "active" : ""} onClick={() => setTab("messages")}>Messages</button>
        {admin && <button className={tab === "setup" ? "active" : ""} onClick={() => setTab("setup")}>Setup</button>}
        {admin && <button className={tab === "templates" ? "active" : ""} onClick={() => setTab("templates")}>Templates</button>}
      </div>
      {tab === "messages" && <Messages me={me} />}
      {tab === "setup" && admin && <Setup />}
      {tab === "templates" && admin && <Templates />}
    </div>
  );
}
