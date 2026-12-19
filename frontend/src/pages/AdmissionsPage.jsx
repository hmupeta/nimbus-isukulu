import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

const LABEL = { APPLIED: "applied", SCREENED: "screened", OFFERED: "offered", ACCEPTED: "accepted", ENROLLED: "enrolled", DECLINED: "declined", REJECTED: "rejected" };

/** Applications: screening, offers, acceptance (which enrols the student), and the full record of every stage. */
export default function AdmissionsPage() {
  const [rows, setRows] = useState([]);
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState(null);
  const [classes, setClasses] = useState([]);
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => apiClient.get("/admissions/applications", { params: status ? { status } : {} }).then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { apiClient.get("/classes").then((r) => setClasses(r.data)); }, []);
  useEffect(() => { load(); }, [status]); // eslint-disable-line
  async function show(a) { const r = await apiClient.get(`/admissions/applications/${a.id}`); setOpen(r.data); }
  async function move(to, extra = {}) {
    setError(""); setMsg("");
    try {
      const r = await apiClient.post(`/admissions/applications/${open.id}/move`, { to, ...extra });
      setOpen(r.data); setForm(null); setMsg(to === "ACCEPTED" ? `Accepted and enrolled as ${r.data.enrolledAs}.` : `Moved to ${LABEL[to]}.`); load();
    } catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="page">
      <PageHeader title="Admissions" subtitle="Applications from the public form. Accepting one creates the student and links the parent." />
      <div className="alert alert-info">Share this link so families can apply: <strong>{window.location.origin}/apply/YOUR-SCHOOL-CODE</strong></div>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="filters"><select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All applications</option>{Object.keys(LABEL).map((k) => <option key={k} value={k}>{LABEL[k]}</option>)}</select></div>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>No.</th><th>Applicant</th><th>Applying for</th><th>Parent</th><th>Status</th><th>Submitted</th><th /></tr></thead>
        <tbody>{rows.map((a) => (
          <tr key={a.id}><td>{a.applicationNo}</td><td>{a.name}</td><td>{a.applyingFor || "—"}</td><td>{a.guardian}<div className="muted small">{a.guardianPhone || a.guardianEmail}</div></td>
            <td><span className={`chip ${a.status === "ENROLLED" || a.status === "ACCEPTED" ? "chip-ok" : a.status === "REJECTED" || a.status === "DECLINED" ? "chip-bad" : "chip-warn"}`}>{LABEL[a.status]}</span></td>
            <td>{fmtDate(a.submittedAt?.slice(0, 10))}</td><td className="actions-col"><ActionButton icon="eye" label="Open" onClick={() => show(a)} /></td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={7} className="muted">No applications yet.</td></tr>}</tbody>
      </table></div>

      {open && (
        <Modal title={`${open.applicationNo} · ${open.name}`} onClose={() => { setOpen(null); setForm(null); }}>
          <p className="muted small">Parent: {open.guardian} · {open.guardianPhone || open.guardianEmail} · applying for {open.applyingFor || "any class"}</p>
          {open.screeningScore != null && <p>Screening score: <strong>{open.screeningScore}</strong> {open.screeningNotes && <span className="muted">· {open.screeningNotes}</span>}</p>}
          {open.offerClass && <p>Offer: {open.offerClass}, reply by {fmtDate(open.offerDeadline)}</p>}
          {open.enrolledAs && <p className="text-green"><strong>Enrolled as {open.enrolledAs}</strong></p>}
          <div className="timeline">{open.stages.map((s, i) => (
            <div key={i} className="tl-row"><strong>{LABEL[s.to] || s.to}</strong> <span className="muted small">{fmtDate(s.at?.slice(0, 10))} · {s.by}</span>{s.note && <div className="small">{s.note}</div>}</div>
          ))}</div>
          <div className="form-actions" style={{ justifyContent: "flex-start", flexWrap: "wrap" }}>
            {open.status === "APPLIED" && <ActionButton icon="check" label="Screen" tone="primary" onClick={() => setForm({ kind: "SCREENED", score: "", note: "" })} />}
            {open.status === "APPLIED" && <ActionButton icon="x" label="Reject" tone="danger" onClick={() => setForm({ kind: "REJECTED", note: "" })} />}
            {open.status === "SCREENED" && <ActionButton icon="plus" label="Make an offer" tone="primary" onClick={() => setForm({ kind: "OFFERED", classId: open.applyingFor ? "" : "", deadline: "", note: "" })} />}
            {open.status === "SCREENED" && <ActionButton icon="x" label="Reject" tone="danger" onClick={() => setForm({ kind: "REJECTED", note: "" })} />}
            {open.status === "OFFERED" && <ActionButton icon="check" label="Accept and enrol" tone="primary" onClick={() => move("ACCEPTED", { note: "Accepted by parent" })} />}
            {open.status === "OFFERED" && <ActionButton icon="x" label="Declined by parent" tone="danger" onClick={() => move("DECLINED", { note: "Declined" })} />}
          </div>
          {form && (
            <form className="form" onSubmit={(e) => { e.preventDefault(); const f = form; move(f.kind, { score: f.score, note: f.note, offer_class_id: f.classId, offer_deadline: f.deadline }); }}>
              {form.kind === "SCREENED" && <label className="field required"><span>Screening score (0-100)</span><input type="number" min="0" max="100" value={form.score} onChange={(e) => setForm({ ...form, score: e.target.value })} required /></label>}
              {form.kind === "OFFERED" && <>
                <label className="field required"><span>Offer a place in</span><select value={form.classId} onChange={(e) => setForm({ ...form, classId: e.target.value })} required><option value="">Choose…</option>{classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
                <label className="field required"><span>Reply by</span><input type="date" value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} required /></label></>}
              <label className="field"><span>Note (kept on record)</span><input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></label>
              <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Save</button></div>
            </form>
          )}
        </Modal>
      )}
    </div>
  );
}
