import { useEffect, useState } from "react";
import QRCode from "qrcode";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

/** The school's public website: settings, hero pictures, news, gallery and events. Families see only what is published here. */
export default function SiteManagerPage() {
  const [tab, setTab] = useState("settings");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [info, setInfo] = useState(null);
  useEffect(() => { apiClient.get("/site/settings").then((r) => setInfo(r.data)).catch(() => {}); }, []);
  const address = info ? `${window.location.origin}/site/${info.slug}` : "";
  const [qr, setQr] = useState("");
  useEffect(() => { if (address) QRCode.toDataURL(address, { width: 360, margin: 2 }).then(setQr).catch(() => {}); }, [address]);
  return (
    <div className="page">
      <PageHeader title="School website" subtitle="Your public website, where families find you and apply. Nothing is shown until you publish it." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      {info && (
        <div className="card site-address">
          <div>
            <strong>Your public website</strong>
            <div className="small muted">{info.published ? "Live. Share this address with parents and prospective families." : "Not live yet. Tick Publish in Settings, then share this address."}</div>
            <code className="site-url">{address}</code>
          </div>
          <div className="site-address-actions">
            {qr && <a className="site-qr" href={qr} download="school-website-qr.png" title="Download QR code for letters and posters"><img src={qr} alt="QR code for the school website" /><span className="small">Download QR</span></a>}
            <button onClick={() => navigator.clipboard?.writeText(address).then(() => setMsg("Address copied."))}><Icon name="file" size={16} /> Copy address</button>
            <a className="primary site-open" href={address} target="_blank" rel="noreferrer"><Icon name="eye" size={16} /> Open website</a>
          </div>
        </div>
      )}
      <div className="tabs">
        {[["settings", "Settings"], ["hero", "Hero pictures"], ["news", "News"], ["gallery", "Gallery"], ["events", "Events"]].map(([k, l]) =>
          <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      {tab === "settings" && <Settings setError={setError} setMsg={setMsg} />}
      {tab === "hero" && <Hero setError={setError} setMsg={setMsg} />}
      {tab === "news" && <News setError={setError} setMsg={setMsg} />}
      {tab === "gallery" && <Gallery setError={setError} setMsg={setMsg} />}
      {tab === "events" && <Events setError={setError} setMsg={setMsg} />}
    </div>
  );
}

function Settings({ setError, setMsg }) {
  const [s, setS] = useState(null);
  useEffect(() => { apiClient.get("/site/settings").then((r) => setS(r.data)).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  if (!s) return null;
  const set = (k, v) => setS({ ...s, [k]: v });
  async function save() {
    setError(""); setMsg("");
    try { const r = await apiClient.put("/site/settings", s); setS(r.data); setMsg(r.data.published ? "Saved. Your website is live." : "Saved. Your website is still hidden until you publish it."); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <form className="card form" onSubmit={(e) => { e.preventDefault(); save(); }}>
      <label className="field check"><input type="checkbox" checked={!!s.published} onChange={(e) => set("published", e.target.checked)} /><span><strong>Publish the website</strong> (families can see it)</span></label>
      <label className="field"><span>Tagline</span><input value={s.tagline} onChange={(e) => set("tagline", e.target.value)} /></label>
      <label className="field"><span>About the school</span><textarea rows={4} value={s.about} onChange={(e) => set("about", e.target.value)} /></label>
      <div className="filters">
        <label className="field"><span>Phone</span><input value={s.phone} onChange={(e) => set("phone", e.target.value)} /></label>
        <label className="field"><span>Email</span><input type="email" value={s.email} onChange={(e) => set("email", e.target.value)} /></label>
        <label className="field"><span>WhatsApp number</span><input value={s.whatsapp} onChange={(e) => set("whatsapp", e.target.value)} /></label>
      </div>
      <label className="field"><span>Address</span><input value={s.address} onChange={(e) => set("address", e.target.value)} /></label>
      <div className="filters">
        <label className="field"><span>Map link</span><input value={s.mapUrl} onChange={(e) => set("mapUrl", e.target.value)} /></label>
        <label className="field"><span>Facebook page</span><input value={s.facebookUrl} onChange={(e) => set("facebookUrl", e.target.value)} /></label>
      </div>
      <label className="field"><span>Brand colour</span><input type="color" value={s.accent} onChange={(e) => set("accent", e.target.value)} /></label>
      <label className="field check"><input type="checkbox" checked={!!s.admissionsOpen} onChange={(e) => set("admissionsOpen", e.target.checked)} /><span>Accept online applications</span></label>
      <label className="field"><span>Admissions message</span><input value={s.admissionsNote} onChange={(e) => set("admissionsNote", e.target.value)} placeholder="e.g. Applications for 2027 close on 31 March" /></label>
      <div className="form-actions"><button className="primary"><Icon name="check" size={16} /> Save</button></div>
    </form>
  );
}

function Hero({ setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ title: "", subtitle: "", button_label: "", button_url: "", order: 0, image: null });
  const load = () => apiClient.get("/site/hero").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  async function add(e) {
    e.preventDefault(); setError("");
    const fd = new FormData();
    Object.entries(f).forEach(([k, v]) => { if (v !== null && v !== "") fd.append(k, v); });
    try { await apiClient.post("/site/hero", fd, { headers: { "Content-Type": undefined } }); setF({ title: "", subtitle: "", button_label: "", button_url: "", order: 0, image: null }); setMsg("Picture added to the slider."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function patch(r, body) { setError(""); try { await apiClient.patch(`/site/hero/${r.id}`, body); load(); } catch (err) { setError(errorText(err)); } }
  async function del(r) { setError(""); try { await apiClient.delete(`/site/hero/${r.id}`); load(); } catch (err) { setError(errorText(err)); } }
  return (
    <>
      <form className="card form" onSubmit={add}>
        <h3><Icon name="plus" size={18} /> Add a picture to the slider</h3>
        <label className="field required"><span>Picture (JPG, PNG or WebP, up to 5 MB)</span><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setF({ ...f, image: e.target.files[0] || null })} required /></label>
        <label className="field required"><span>Headline</span><input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} required /></label>
        <label className="field"><span>Short line under the headline</span><input value={f.subtitle} onChange={(e) => setF({ ...f, subtitle: e.target.value })} /></label>
        <div className="filters">
          <label className="field"><span>Button text</span><input value={f.button_label} onChange={(e) => setF({ ...f, button_label: e.target.value })} /></label>
          <label className="field"><span>Button goes to</span><input value={f.button_url} onChange={(e) => setF({ ...f, button_url: e.target.value })} placeholder="#contact or a web address" /></label>
          <label className="field"><span>Order</span><input type="number" value={f.order} onChange={(e) => setF({ ...f, order: e.target.value })} /></label>
        </div>
        <div className="form-actions"><button className="primary">Add slide</button></div>
      </form>
      <div className="card-grid">{rows.map((r) => (
        <div key={r.id} className={`card slide-card ${r.active ? "" : "off"}`}>
          {r.imageUrl && <img src={r.imageUrl} alt="" />}
          <strong>{r.title}</strong><div className="muted small">{r.subtitle}</div>
          <div className="form-actions" style={{ justifyContent: "space-between" }}>
            <button onClick={() => patch(r, { active: !r.active })}>{r.active ? "Hide" : "Show"}</button>
            <IconAction icon="trash" label="Delete" tone="danger" onClick={() => del(r)} />
          </div>
        </div>
      ))}{rows.length === 0 && <p className="muted">No slides yet. Add a picture to start the slider.</p>}</div>
    </>
  );
}

function News({ setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ title: "", body: "", published: true, image: null });
  const load = () => apiClient.get("/site/news").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  async function add(e) {
    e.preventDefault(); setError("");
    const fd = new FormData();
    Object.entries(f).forEach(([k, v]) => { if (v !== null && v !== "") fd.append(k, v); });
    try { await apiClient.post("/site/news", fd, { headers: { "Content-Type": undefined } }); setF({ title: "", body: "", published: true, image: null }); setMsg("News saved."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function toggle(r) { try { await apiClient.patch(`/site/news/${r.id}`, { published: !r.published }); load(); } catch (err) { setError(errorText(err)); } }
  async function del(r) { try { await apiClient.delete(`/site/news/${r.id}`); load(); } catch (err) { setError(errorText(err)); } }
  return (
    <>
      <form className="card form" onSubmit={add}>
        <h3><Icon name="message" size={18} /> Write news</h3>
        <label className="field required"><span>Headline</span><input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} required /></label>
        <label className="field required"><span>Story</span><textarea rows={4} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} required /></label>
        <label className="field"><span>Picture (optional)</span><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setF({ ...f, image: e.target.files[0] || null })} /></label>
        <label className="field check"><input type="checkbox" checked={f.published} onChange={(e) => setF({ ...f, published: e.target.checked })} /><span>Publish now</span></label>
        <div className="form-actions"><button className="primary">Save news</button></div>
      </form>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Headline</th><th>Status</th><th>Date</th><th /></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}><td>{r.title}</td><td><span className={`chip ${r.published ? "chip-ok" : "chip-muted"}`}>{r.published ? "published" : "draft"}</span></td>
            <td>{fmtDate(r.publishedAt?.slice(0, 10))}</td>
            <td className="actions-col"><ActionButton icon={r.published ? "ban" : "check"} label={r.published ? "Unpublish" : "Publish"} onClick={() => toggle(r)} /><IconAction icon="trash" label="Delete" tone="danger" onClick={() => del(r)} /></td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={4} className="muted">No news yet.</td></tr>}</tbody>
      </table></div>
    </>
  );
}

function Gallery({ setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ album: "General", caption: "", image: null });
  const load = () => apiClient.get("/site/gallery").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  async function add(e) {
    e.preventDefault(); setError("");
    const fd = new FormData();
    Object.entries(f).forEach(([k, v]) => { if (v !== null && v !== "") fd.append(k, v); });
    try { await apiClient.post("/site/gallery", fd, { headers: { "Content-Type": undefined } }); setMsg("Picture added."); setF({ ...f, caption: "", image: null }); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function del(r) { try { await apiClient.delete(`/site/gallery/${r.id}`); load(); } catch (err) { setError(errorText(err)); } }
  return (
    <>
      <form className="card form" onSubmit={add}>
        <h3><Icon name="plus" size={18} /> Add to the gallery</h3>
        <div className="filters">
          <label className="field required"><span>Album</span><input value={f.album} onChange={(e) => setF({ ...f, album: e.target.value })} required /></label>
          <label className="field"><span>Caption</span><input value={f.caption} onChange={(e) => setF({ ...f, caption: e.target.value })} /></label>
        </div>
        <label className="field required"><span>Picture (JPG, PNG or WebP, up to 5 MB)</span><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setF({ ...f, image: e.target.files[0] || null })} required /></label>
        <div className="form-actions"><button className="primary">Add picture</button></div>
      </form>
      <div className="card-grid">{rows.map((r) => (
        <div key={r.id} className="card slide-card">{r.imageUrl && <img src={r.imageUrl} alt="" />}<div className="muted small">{r.album}{r.caption ? ` · ${r.caption}` : ""}</div>
          <IconAction icon="trash" label="Delete" tone="danger" onClick={() => del(r)} /></div>
      ))}</div>
    </>
  );
}

function Events({ setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ title: "", starts_on: "", ends_on: "", location: "", description: "" });
  const load = () => apiClient.get("/site/events").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  async function add(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/site/events", { ...f, ends_on: f.ends_on || null }); setF({ title: "", starts_on: "", ends_on: "", location: "", description: "" }); setMsg("Event added."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function del(r) { try { await apiClient.delete(`/site/events/${r.id}`); load(); } catch (err) { setError(errorText(err)); } }
  return (
    <>
      <form className="card form" onSubmit={add}>
        <h3><Icon name="calendar" size={18} /> Add an event</h3>
        <label className="field required"><span>Title</span><input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} required /></label>
        <div className="filters">
          <label className="field required"><span>Starts</span><input type="date" value={f.starts_on} onChange={(e) => setF({ ...f, starts_on: e.target.value })} required /></label>
          <label className="field"><span>Ends</span><input type="date" value={f.ends_on} onChange={(e) => setF({ ...f, ends_on: e.target.value })} /></label>
          <label className="field"><span>Where</span><input value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /></label>
        </div>
        <div className="form-actions"><button className="primary">Add event</button></div>
      </form>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Event</th><th>Starts</th><th>Where</th><th /></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}><td>{r.title}</td><td>{fmtDate(r.startsOn)}</td><td>{r.location || "—"}</td><td className="actions-col"><IconAction icon="trash" label="Delete" tone="danger" onClick={() => del(r)} /></td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={4} className="muted">No events yet.</td></tr>}</tbody>
      </table></div>
    </>
  );
}
