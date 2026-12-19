import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { ActionButton } from "./Icon";
import { ErrorBox, InfoBox } from "./ui";
import { errorText } from "../format";

/** The school's own logo. It appears on the sidebar, invoices, receipts, report cards and the school website. */
export default function SchoolLogoCard() {
  const [p, setP] = useState(null);
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => apiClient.get("/school/profile").then((r) => setP(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  async function save() {
    if (!file) return;
    setError(""); setMsg("");
    const fd = new FormData();
    fd.append("school_type", p.schoolType);
    fd.append("logo", file);
    try { const r = await apiClient.put("/school/profile", fd, { headers: { "Content-Type": undefined } }); setP(r.data); setFile(null); setMsg("Logo saved. It now appears on the school's documents."); }
    catch (e) { setError(errorText(e)); }
  }
  async function remove() {
    setError(""); setMsg("");
    try { const r = await apiClient.put("/school/profile", { school_type: p.schoolType, remove_logo: true }); setP(r.data); setMsg("Logo removed."); }
    catch (e) { setError(errorText(e)); }
  }
  if (!p) return <ErrorBox message={error} />;
  return (
    <section className="card school-logo-card">
      <div className="logo-preview">{p.logoUrl ? <img src={p.logoUrl} alt="School logo" /> : <span className="muted">No logo yet</span>}</div>
      <div className="logo-actions">
        <h3>School logo</h3>
        <p className="muted small">Shown at the top of invoices, receipts and report cards, and on the school website. Use a square PNG or JPG, up to 2 MB, with a transparent or plain background.</p>
        <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
        <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setFile(e.target.files[0] || null)} />
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <ActionButton icon="check" label="Save logo" tone="primary" onClick={save} />
          {p.logoUrl && <ActionButton icon="trash" label="Remove logo" tone="danger" onClick={remove} />}
        </div>
      </div>
    </section>
  );
}
