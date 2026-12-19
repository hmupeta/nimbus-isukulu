import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ActionButton } from "../components/Icon";
import { Badge, ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

const SEV = { MINOR: "Minor", MAJOR: "Major", SERIOUS: "Serious" };

/** Record and review offences. Parents see the same record on their child's Conduct tab, straight away. */
export default function ConductPage({ me }) {
  const [rows, setRows] = useState(null);
  const [types, setTypes] = useState([]);
  const [students, setStudents] = useState([]);
  const [form, setForm] = useState(null);
  const [voiding, setVoiding] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const canVoid = ["ADMIN", "HEADMASTER"].includes(me.role);

  const load = () => apiClient.get("/conduct/offences").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => {
    load();
    apiClient.get("/conduct/offence-types").then((r) => setTypes(r.data.filter((t) => t.active)));
    apiClient.get("/students").then((r) => setStudents(r.data));
  }, []);

  async function save(e) {
    e.preventDefault(); setError("");
    try {
      await apiClient.post("/conduct/offences", { student_id: form.studentId, offence_type_id: form.typeId, occurred_on: form.date, description: form.description, action_taken: form.action });
      setForm(null); setMsg("Offence recorded. The parent can see it now."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function doVoid() {
    try { await apiClient.post(`/conduct/offences/${voiding.id}/void`, { reason: voiding.reason }); setVoiding(null); load(); }
    catch (err) { setError(errorText(err)); }
  }

  return (
    <div className="page">
      <PageHeader title="Conduct & discipline" subtitle="Every offence is recorded against the student. Mistakes are voided with a reason, never deleted.">
        <ActionButton icon="plus" label="Record offence" tone="primary" onClick={() => setForm({ studentId: "", typeId: "", date: new Date().toISOString().slice(0, 10), description: "", action: "" })} />
      </PageHeader>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Date</th><th>Student</th><th>Class</th><th>Offence</th><th>Severity</th><th>Details</th><th>Recorded by</th><th /></tr></thead>
        <tbody>
          {rows?.map((o) => (
            <tr key={o.id} className={o.voided ? "void" : ""}>
              <td>{fmtDate(o.occurredOn)}</td><td>{o.studentName}</td><td>{o.className}</td><td>{o.offenceType}</td>
              <td><Badge status={o.severity === "SERIOUS" ? "FAILED" : o.severity === "MAJOR" ? "PENDING" : "DRAFT"} />{" "}{SEV[o.severity]}</td>
              <td>{o.description}{o.actionTaken && <div className="muted small">Action: {o.actionTaken}</div>}{o.voided && <div className="text-red small">Voided: {o.voidReason}</div>}</td>
              <td className="muted">{o.recordedBy || "—"}</td>
              <td className="actions-col">{canVoid && !o.voided && <ActionButton icon="ban" label="Void" tone="danger" onClick={() => setVoiding({ id: o.id, reason: "" })} />}</td>
            </tr>
          ))}
          {rows?.length === 0 && <tr><td colSpan={8} className="muted">No offences recorded.</td></tr>}
        </tbody>
      </table></div>

      {form && (
        <Modal title="Record an offence" onClose={() => setForm(null)}>
          <form className="form" onSubmit={save}>
            <label className="field required"><span>Student</span>
              <select value={form.studentId} onChange={(e) => setForm({ ...form, studentId: e.target.value })} required>
                <option value="">Choose…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName} ({s.className})</option>)}</select></label>
            <label className="field required"><span>Offence</span>
              <select value={form.typeId} onChange={(e) => setForm({ ...form, typeId: e.target.value })} required>
                <option value="">Choose…</option>{types.map((t) => <option key={t.id} value={t.id}>{t.name} ({SEV[t.severity]})</option>)}</select></label>
            <label className="field"><span>Date</span><input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></label>
            <label className="field"><span>What happened</span><textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <label className="field"><span>Action taken</span><input value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })} /></label>
            <ErrorBox message={error} />
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary"><Icon name="check" size={16} /> Save record</button></div>
          </form>
        </Modal>
      )}
      {voiding && (
        <Modal title="Void this record" onClose={() => setVoiding(null)}>
          <p className="muted">The record stays on file, marked as voided with your reason.</p>
          <label className="field required"><span>Reason</span><input value={voiding.reason} onChange={(e) => setVoiding({ ...voiding, reason: e.target.value })} /></label>
          <div className="form-actions"><button onClick={() => setVoiding(null)}>Cancel</button><button className="danger" disabled={!voiding.reason.trim()} onClick={doVoid}>Void record</button></div>
        </Modal>
      )}
    </div>
  );
}
