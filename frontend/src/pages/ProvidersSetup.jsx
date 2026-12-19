import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox } from "../components/ui";
import { errorText } from "../format";

/** Direct connections to mobile money and card providers, each with its own test. Blank secret boxes keep what is stored. */
export default function ProvidersSetup() {
  const [v, setV] = useState(null);
  const [s, setS] = useState({ mtnSub: "", mtnKey: "", airtelSecret: "", stripeKey: "", stripeWh: "", paypalSecret: "" });
  const [errs, setErrs] = useState({});
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState("");

  const load = () => apiClient.get("/payments/settings").then((r) => setV(r.data)).catch((e) => setNote({ ok: false, text: errorText(e) }));
  useEffect(() => { load(); }, []);
  if (!v) return <ErrorBox message={note?.text} />;
  const set = (k, val) => setV({ ...v, [k]: val });
  const field = (label, control, errKey, help) => (
    <label className="field"><span>{label}</span>{control}{errKey && errs[errKey] && <small className="text-red">{errs[errKey]}</small>}{help && <small className="muted">{help}</small>}</label>
  );

  async function save(e) {
    e.preventDefault(); setNote(null); setErrs({});
    const payload = {
      mtnProvider: v.mtnProvider, mtnEnv: v.mtnEnv, mtnApiUser: v.mtnApiUser, mtnSubscriptionKey: s.mtnSub, mtnApiKey: s.mtnKey,
      airtelProvider: v.airtelProvider, airtelEnv: v.airtelEnv, airtelClientId: v.airtelClientId, airtelClientSecret: s.airtelSecret,
      stripeSecretKey: s.stripeKey, stripeWebhookSecret: s.stripeWh,
      paypalEnv: v.paypalEnv, paypalClientId: v.paypalClientId, paypalSecret: s.paypalSecret,
      intlCurrency: v.intlCurrency, intlRate: v.intlRate, enabled: { stripe: v.enabled.stripe, paypal: v.enabled.paypal },
    };
    try {
      const r = await apiClient.put("/payments/settings", payload);
      setV(r.data);
      setS({ mtnSub: "", mtnKey: "", airtelSecret: "", stripeKey: "", stripeWh: "", paypalSecret: "" });
      setNote({ ok: true, text: `Saved at ${new Date().toLocaleTimeString()}. Stored values are shown on each card.` });
    } catch (err) {
      const d = err?.response?.data || {};
      const map = {};
      Object.keys(d).forEach((k) => { map[k.replace(/_([a-z])/g, (_, c) => c.toUpperCase())] = Array.isArray(d[k]) ? d[k][0] : d[k]; });
      setErrs(map);
      setNote({ ok: false, text: "Not saved. Fix the highlighted field, then save again." + (d.detail ? ` ${d.detail}` : "") });
    }
  }

  async function test(label, url, providerKey) {
    setBusy(providerKey); setNote(null);
    try {
      const r = await apiClient.post(url);
      setNote({ ok: !!r.data.ok, text: `${label}: ${r.data.message || (r.data.ok ? "connected" : "failed")}` });
    } catch (err) { setNote({ ok: false, text: `${label}: ${errorText(err)}` }); }
    finally { setBusy(""); }
  }

  async function sandboxUser() {
    setBusy("mtn-sandbox"); setNote(null);
    try {
      const r = await apiClient.post("/payments/mtn/sandbox-credentials");
      setV(r.data);
      setNote({ ok: true, text: r.data.message || "Sandbox API user and key created and saved." });
    } catch (err) { setNote({ ok: false, text: errorText(err) }); }
    finally { setBusy(""); }
  }

  const stored = (on) => <span className={`chip ${on ? "chip-ok" : "chip-muted"}`}>{on ? "stored" : "not set"}</span>;

  return (
    <form onSubmit={save} className="providers">
      <InfoBox message="Each provider has its own card. Save once for everything, then test each one. Leave a secret box empty to keep the value already stored." />
      <ErrorBox message={note && !note.ok ? note.text : ""} />
      {note && note.ok && <InfoBox tone="success" message={note.text} />}

      <section className="card spaced provider-card">
        <header><span className="logo-tile" style={{ background: "#FFCB05", color: "#1f1f1f" }}>M</span>
          <div><h3>MTN MoMo (direct)</h3><p className="muted small">Collect payments straight from MTN, without Lipila. Needs MTN developer API access.</p></div></header>
        {field("Connection", <select value={v.mtnProvider} onChange={(e) => set("mtnProvider", e.target.value)}>
          <option value="LIPILA">Through Lipila (default)</option><option value="MTN_DIRECT">Direct to MTN</option></select>, "mtnProvider")}
        {field("Environment", <select value={v.mtnEnv} onChange={(e) => set("mtnEnv", e.target.value)}>
          <option value="sandbox">Sandbox (no real money)</option><option value="mtnzambia">Production (MTN Zambia, real money)</option></select>, "mtnEnv")}
        {field("API user ID", <input value={v.mtnApiUser || ""} onChange={(e) => set("mtnApiUser", e.target.value)} placeholder="9f92971b-cd2e-4feb-9053-0b14d53ac4f5" />, "mtnApiUser",
          "A long code. In sandbox the button below creates it for you; in production MTN issues it.")}
        {field(<>Subscription key (Collections, primary) {stored(v.hasMtnSubscriptionKey)}</>, <input type="password" value={s.mtnSub} onChange={(e) => setS({ ...s, mtnSub: e.target.value })} placeholder={v.hasMtnSubscriptionKey ? "•••••• stored — type to replace" : "Paste the primary key"} />, "mtnSubscriptionKey")}
        {field(<>API key {stored(v.hasMtnApiKey)}</>, <input type="password" value={s.mtnKey} onChange={(e) => setS({ ...s, mtnKey: e.target.value })} placeholder={v.hasMtnApiKey ? "•••••• stored — type to replace" : "Generated for the API user"} />, "mtnApiKey")}
        <div className="form-actions" style={{ justifyContent: "flex-start", flexWrap: "wrap" }}>
          {v.mtnEnv === "sandbox" && <ActionButton icon="plus" label={busy === "mtn-sandbox" ? "Creating…" : "Create sandbox API user"} onClick={sandboxUser} />}
          <ActionButton icon="refresh" label={busy === "mtn" ? "Testing…" : "Test MTN connection"} tone="primary" onClick={() => test("MTN", "/payments/mtn/test", "mtn")} />
        </div>
      </section>

      <section className="card spaced provider-card">
        <header><span className="logo-tile" style={{ background: "#E30613" }}>A</span>
          <div><h3>Airtel Money (direct)</h3><p className="muted small">Connect straight to Airtel instead of through Lipila.</p></div></header>
        {field("Connection", <select value={v.airtelProvider} onChange={(e) => set("airtelProvider", e.target.value)}>
          <option value="LIPILA">Through Lipila (default)</option><option value="AIRTEL_DIRECT">Direct to Airtel</option></select>, "airtelProvider")}
        {field("Environment", <select value={v.airtelEnv} onChange={(e) => set("airtelEnv", e.target.value)}>
          <option value="uat">Testing (no real money)</option><option value="production">Production (real money)</option></select>, "airtelEnv")}
        {field("Client ID", <input value={v.airtelClientId || ""} onChange={(e) => set("airtelClientId", e.target.value)} />, "airtelClientId")}
        {field(<>Client secret {stored(v.hasAirtelClientSecret)}</>, <input type="password" value={s.airtelSecret} onChange={(e) => setS({ ...s, airtelSecret: e.target.value })} placeholder={v.hasAirtelClientSecret ? "•••••• stored — type to replace" : "From the Airtel developer portal"} />, "airtelClientSecret")}
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <ActionButton icon="refresh" label={busy === "airtel" ? "Testing…" : "Test Airtel connection"} tone="primary" onClick={() => test("Airtel", "/payments/test-connection/airtel", "airtel")} />
        </div>
      </section>

      <section className="card spaced provider-card">
        <header><span className="logo-tile" style={{ background: "#635BFF" }}>S</span>
          <div><h3>Stripe (cards)</h3><p className="muted small">Card payments for parents. Needs a Stripe account in a country Stripe supports.</p></div></header>
        {field(<>Secret key {stored(v.hasStripeSecretKey)}</>, <input type="password" value={s.stripeKey} onChange={(e) => setS({ ...s, stripeKey: e.target.value })} placeholder="sk_test_… or sk_live_…" />, "stripeSecretKey",
          "Starts with sk_. Never paste the publishable key (pk_).")}
        {field("Webhook signing secret (optional)", <input type="password" value={s.stripeWh} onChange={(e) => setS({ ...s, stripeWh: e.target.value })} placeholder="whsec_…" />, "stripeWebhookSecret")}
        <label className="field check"><input type="checkbox" checked={!!v.enabled.stripe} onChange={(e) => set("enabled", { ...v.enabled, stripe: e.target.checked })} /><span>Offer card payments through Stripe to parents</span></label>
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <ActionButton icon="refresh" label={busy === "stripe" ? "Testing…" : "Test Stripe connection"} tone="primary" onClick={() => test("Stripe", "/payments/test-connection/stripe", "stripe")} />
        </div>
      </section>

      <section className="card spaced provider-card">
        <header><span className="logo-tile" style={{ background: "#00457C" }}>P</span>
          <div><h3>PayPal</h3><p className="muted small">International card and PayPal payments.</p></div></header>
        {field("Environment", <select value={v.paypalEnv} onChange={(e) => set("paypalEnv", e.target.value)}><option value="sandbox">Sandbox (testing)</option><option value="live">Live (real money)</option></select>, "paypalEnv")}
        {field("Client ID", <input value={v.paypalClientId || ""} onChange={(e) => set("paypalClientId", e.target.value)} />, "paypalClientId")}
        {field(<>Secret {stored(v.hasPaypalSecret)}</>, <input type="password" value={s.paypalSecret} onChange={(e) => setS({ ...s, paypalSecret: e.target.value })} />, "paypalSecret")}
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <ActionButton icon="refresh" label={busy === "paypal" ? "Testing…" : "Test PayPal connection"} tone="primary" onClick={() => test("PayPal", "/payments/test-connection/paypal", "paypal")} />
        </div>
      </section>

      <section className="card spaced provider-card">
        <header><span className="logo-tile" style={{ background: "#0B6E4F" }}>Z</span>
          <div><h3>Zamtel Kwacha (direct)</h3><p className="muted small">Not yet available directly. Zamtel collections are taken through Lipila for now.</p></div></header>
        <p className="muted small">Direct Zamtel connection needs Zamtel's collections API documentation and developer access. Once the school has that, it can be connected here the same way as MTN and Airtel.</p>
      </section>

      <div className="form-actions" style={{ position: "sticky", bottom: 0, background: "var(--bg, #f1f5f9)", padding: "12px 0" }}>
        <button className="primary"><Icon name="check" size={16} /> Save all connections</button>
      </div>
    </form>
  );
}
