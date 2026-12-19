import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Admin: at year end, move a class up (or graduate it). Past results and invoices are not touched. */
export default function PromotionPage() {
  const [classes, setClasses] = useState([]);
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [action, setAction] = useState("PROMOTE");
  const [students, setStudents] = useState([]);
  const [picked, setPicked] = useState({});
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => { apiClient.get("/classes").then((r) => setClasses(r.data)).catch((e) => setError(errorText(e))); }, []);

  const loadStudents = (id) => {
    if (!id) { setStudents([]); return; }
    apiClient.get("/students", { params: { classId: id } }).then((r) => {
      const active = r.data.filter((s) => s.status === "ACTIVE");
      setStudents(active);
      setPicked(Object.fromEntries(active.map((s) => [s.id, true])));
    });
  };
  useEffect(() => { loadStudents(fromId); }, [fromId]);

  const ids = students.filter((s) => picked[s.id]).map((s) => s.id);

  async function go() {
    const what = action === "PROMOTE" ? "move these students to the new class" : "mark these students as graduated (they leave the school)";
    if (!window.confirm(`Are you sure you want to ${what}? Their past results and invoices stay as they are.`)) return;
    setError(""); setMessage("");
    try {
      const r = await apiClient.post("/promotions", { action, fromClassId: fromId, toClassId: action === "PROMOTE" ? toId : null, studentIds: ids });
      setMessage(action === "PROMOTE" ? `Moved ${r.data.moved} student(s) to ${r.data.toClassName}.` : `Marked ${r.data.moved} student(s) as graduated.`);
      loadStudents(fromId);
      apiClient.get("/classes").then((c) => setClasses(c.data));
    } catch (e) { setError(errorText(e)); }
  }

  return (
    <div className="page">
      <PageHeader title="Year-end promotion" subtitle="Create next year's classes first (Classes), then move each class up here. Untick a student who is repeating." />
      <ErrorBox message={error} />
      <InfoBox tone="success" message={message} />
      <div className="card spaced form" style={{ maxWidth: 620 }}>
        <label className="field required"><span>Move students from class</span>
          <select value={fromId} onChange={(e) => setFromId(e.target.value)}>
            <option value="">Choose…</option>
            {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.academicYearName}) · {c.studentCount} students</option>)}
          </select></label>
        <div className="field">
          <label className="field check"><input type="radio" name="act" checked={action === "PROMOTE"} onChange={() => setAction("PROMOTE")} /><span>Promote to another class</span></label>
          <label className="field check"><input type="radio" name="act" checked={action === "GRADUATE"} onChange={() => setAction("GRADUATE")} /><span>Graduate (they leave the school)</span></label>
        </div>
        {action === "PROMOTE" && (
          <label className="field required"><span>Move them to class</span>
            <select value={toId} onChange={(e) => setToId(e.target.value)}>
              <option value="">Choose…</option>
              {classes.filter((c) => c.id !== fromId).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.academicYearName})</option>)}
            </select></label>
        )}
      </div>

      {fromId && (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th style={{ width: 40 }}><input type="checkbox" aria-label="Select all"
                checked={students.length > 0 && ids.length === students.length}
                onChange={(e) => setPicked(Object.fromEntries(students.map((s) => [s.id, e.target.checked])))} /></th><th>Admission no.</th><th>Student</th></tr></thead>
              <tbody>
                {students.map((s) => (
                  <tr key={s.id}>
                    <td><input type="checkbox" aria-label={`Include ${s.firstName} ${s.lastName}`} checked={!!picked[s.id]} onChange={(e) => setPicked({ ...picked, [s.id]: e.target.checked })} /></td>
                    <td>{s.admissionNo}</td><td>{s.firstName} {s.lastName}</td>
                  </tr>
                ))}
                {students.length === 0 && <tr><td colSpan={3} className="muted">No active students in this class.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="form-actions">
            <button className="primary" disabled={ids.length === 0 || (action === "PROMOTE" && !toId)} onClick={go}>
              {action === "PROMOTE" ? `Promote ${ids.length} student(s)` : `Graduate ${ids.length} student(s)`}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
