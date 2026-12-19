import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

/** Sick bay. Clinical notes are visible only to the head teacher, the admin and the boarding warden. Parents never see them. */
export default function InfirmaryPage() {
  const [rows, setRows] = useState([]);
  const [students, setStudents] = useState([]);
  const [open, setOpen] = useState(null);
  const [admit, setAdmit] = useState(false);
  const [sid, setSid] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => apiClient.get("/infirmary/entries").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/students").then((r) => setStudents(r.data)).catch(() => {}); }, []);

  async function show(e) {
    setError("");
    try { const r = await apiClient.get(`/infirmary/entries/${e.id}`); setOpen(r.data); }
    catch (err) { setError(errorText(err)); }
  }
  async function addNote() {
    setError("");
    try { await apiClient.post(`/infirmary/entries/${open.id}/notes`, { text: note }); setNote(""); show(open); setMsg("Note added. Earlier notes cannot be changed."); }
    catch (err) { setError(errorText(err)); }
  }
  async function discharge() {
    setError("");
    try { await apiClient.post(`/infirmary/entries/${open.id}/discharge`); setMsg("Discharged from the sick bay. Parents can see the dates."); setOpen(null); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function doAdmit(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/infirmary/entries", { studentId: sid }); setAdmit(false); setMsg("Admitted to the sick bay."); load(); }
    catch (err) { setError(errorText(err)); }
  }

  return (
    <div className="page">
      <PageHeader title="Sick bay" subtitle="Admissions and clinical notes. Notes are kept permanently and cannot be edited.">
        <ActionButton icon="plus" label="Admit a student" tone="primary" onClick={() => setAdmit(true)} />
      </PageHeader>
      <div className="alert alert-info"><Icon name="shield" size={16} /> Clinical notes are visible only to the head teacher, the admin and the boarding warden. Parents see the dates a child was in the sick bay.</div>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Student</th><th>Admitted</th><th>Discharged</th><th>Status</th><th /></tr></thead>
        <tbody>{rows.map((e) => (
          <tr key={e.id}><td>{e.student}</td><td>{fmtDate(e.admittedOn)}</td><td>{e.dischargedOn ? fmtDate(e.dischargedOn) : "—"}</td>
            <td><span className={`chip ${e.inBay ? "chip-warn" : "chip-muted"}`}>{e.inBay ? "in the bay" : "discharged"}</span></td>
            <td className="actions-col"><ActionButton icon="eye" label="Open record" onClick={() => show(e)} /></td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={5} className="muted">No one in the sick bay.</td></tr>}</tbody>
      </table></div>

      {open && (
        <Modal title={`Clinical record · ${open.student}`} onClose={() => setOpen(null)}>
          <p className="muted small">Admitted {fmtDate(open.admittedOn)}{open.dischargedOn ? ` · discharged ${fmtDate(open.dischargedOn)}` : ""}</p>
          <div className="notes">
            {open.notes.length === 0 && <p className="muted">No notes yet.</p>}
            {open.notes.map((n) => <div key={n.id} className="note-item"><div className="muted small">{n.by} · {new Date(n.at).toLocaleString()}</div><div>{n.text}</div></div>)}
          </div>
          {open.inBay && (
            <>
              <label className="field"><span>Add a note</span><textarea value={note} onChange={(e) => setNote(e.target.value)} /></label>
              <div className="form-actions"><button onClick={addNote} disabled={!note.trim()}>Add note</button><ActionButton icon="check" label="Discharge" tone="primary" onClick={discharge} /></div>
            </>
          )}
        </Modal>
      )}
      {admit && (
        <Modal title="Admit a student" onClose={() => setAdmit(false)}>
          <form className="form" onSubmit={doAdmit}>
            <label className="field required"><span>Student</span>
              <select value={sid} onChange={(e) => setSid(e.target.value)} required><option value="">Choose…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select></label>
            <div className="form-actions"><button type="button" onClick={() => setAdmit(false)}>Cancel</button><button className="primary">Admit</button></div>
          </form>
        </Modal>
      )}
    </div>
  );
}
