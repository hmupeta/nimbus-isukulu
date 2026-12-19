import SchoolLogoCard from "../components/SchoolLogoCard";
import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

export default function SettingsPage() {
  const [v, setV] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => { apiClient.get("/settings").then((r) => setV(r.data)).catch((e) => setError(errorText(e))); }, []);

  async function save(e) {
    e.preventDefault(); setError(""); setMessage("");
    try {
      const r = await apiClient.put("/settings", { paymentInstructions: v.paymentInstructions, contactPhone: v.contactPhone, address: v.address });
      setV(r.data); setMessage("Settings saved.");
    } catch (err) { setError(errorText(err)); }
  }
  if (!v) return <div className="page"><ErrorBox message={error} /></div>;
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  return (
    <div className="page">
      <PageHeader title="School settings" subtitle={`${v.schoolName} · currency ${v.currency}`} />
      <SchoolLogoCard />
      <form className="card form" onSubmit={save}>
        <label className="field"><span>Contact phone</span><input value={v.contactPhone} onChange={set("contactPhone")} /></label>
        <label className="field"><span>Address</span><input value={v.address} onChange={set("address")} /></label>
        <label className="field"><span>How parents should pay fees</span>
          <textarea rows={5} value={v.paymentInstructions} onChange={set("paymentInstructions")} />
          <small className="muted">Shown to parents on every child's Fees page. Include bank details, mobile money numbers and the reference to quote.</small></label>
        <ErrorBox message={error} /><InfoBox message={message} tone="success" />
        <div className="form-actions"><button className="primary">Save settings</button></div>
      </form>
    </div>
  );
}
