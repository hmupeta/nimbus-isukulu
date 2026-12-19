import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

const STATUS = [
  { id: "PRESENT", label: "Present", icon: "check2", tone: "ok" },
  { id: "ABSENT", label: "Absent", icon: "x", tone: "bad" },
  { id: "LATE", label: "Late", icon: "alert", tone: "warn" },
  { id: "EXCUSED", label: "Excused", icon: "shield", tone: "info" },
];
const STAFF_STATUS = [
  { id: "PRESENT", label: "Present", icon: "check2", tone: "ok" },
  { id: "ABSENT", label: "Absent", icon: "x", tone: "bad" },
  { id: "LATE", label: "Late", icon: "alert", tone: "warn" },
  { id: "ON_LEAVE", label: "On leave", icon: "calendar", tone: "info" },
];

/** Registers (class teacher), subject periods (subject teacher), and staff attendance (head teacher). */
export default function AttendancePage({ me }) {
  const isHead = ["ADMIN", "HEADMASTER"].includes(me.role);
  const headOnly = me.role === "HEADMASTER";   // the head teacher records staff attendance only
  const [mode, setMode] = useState(headOnly ? "staff" : "register");
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [rows, setRows] = useState(null);
  const [staff, setStaff] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiClient.get("/classes").then((r) => { setClasses(r.data); if (r.data[0]) setClassId(r.data[0].id); });
    apiClient.get("/subjects").then((r) => setSubjects(r.data));
  }, []);

  async function loadRegister() {
    if (!classId) return;
    setError(""); setMsg("");
    try {
      const url = mode === "register" ? "/attendance/register" : "/attendance/subject";
      const params = { class_id: classId, date, ...(mode === "subject" ? { subject_id: subjectId } : {}) };
      if (mode === "subject" && !subjectId) { setRows(null); return; }
      const r = await apiClient.get(url, { params });
      setRows(r.data.rows.map((x) => ({ ...x, status: x.status || "" })));
    } catch (err) { setError(errorText(err)); }
  }
  useEffect(() => { if (mode !== "staff") loadRegister(); }, [mode, classId, subjectId, date]); // eslint-disable-line

  async function loadStaff() {
    try { const r = await apiClient.get("/attendance/staff", { params: { date } }); setStaff(r.data); } catch (e) { setError(errorText(e)); }
  }
  useEffect(() => { if (mode === "staff" && isHead) loadStaff(); }, [mode, date]); // eslint-disable-line

  const setRow = (sid, status) => setRows((rs) => rs.map((r) => (r.studentId === sid ? { ...r, status } : r)));
  const setStaffRow = (uid, status) => setStaff((rs) => rs.map((r) => (r.userId === uid ? { ...r, status } : r)));

  async function save() {
    setError(""); setMsg("");
    try {
      if (mode === "staff") {
        await apiClient.post("/attendance/staff", { date, marks: staff.filter((s) => s.status).map((s) => ({ user_id: s.userId, status: s.status })) });
        setMsg("Staff attendance saved."); loadStaff(); return;
      }
      const marks = rows.filter((r) => r.status).map((r) => ({ student_id: r.studentId, status: r.status }));
      const url = mode === "register" ? "/attendance/register" : "/attendance/subject";
      const body = { class_id: classId, date, marks, ...(mode === "subject" ? { subject_id: subjectId } : {}) };
      await apiClient.post(url, body);
      setMsg(`Saved ${marks.length} ${mode === "register" ? "register" : "period"} marks.`); loadRegister();
    } catch (err) { setError(errorText(err)); }
  }

  const tabs = (headOnly ? [] : [["register", "Class register"], ["subject", "Subject period"]]).concat(isHead ? [["staff", "Staff attendance"]] : []);
  const statuses = mode === "staff" ? STAFF_STATUS : STATUS;
  const list = mode === "staff" ? staff : rows;
  const counts = (list || []).reduce((a, r) => { if (r.status) a[r.status] = (a[r.status] || 0) + 1; return a; }, {});

  return (
    <div className="page">
      <PageHeader title="Attendance" subtitle="Class registers and subject periods, marked by the teachers responsible. Every change is kept.">
        <button className="primary" onClick={mode === "staff" ? save : save}><Icon name="check" size={16} /> Save</button>
      </PageHeader>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="tabs">{tabs.map(([k, l]) => <button key={k} className={mode === k ? "active" : ""} onClick={() => setMode(k)}>{l}</button>)}</div>
      <div className="filters">
        {mode !== "staff" && (
          <label className="field"><span>Class</span>
            <select value={classId} onChange={(e) => setClassId(e.target.value)}>{classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        )}
        {mode === "subject" && (
          <label className="field"><span>Subject</span>
            <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)}><option value="">Choose…</option>{subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        )}
        <label className="field"><span>Date</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
      </div>
      <div className="stats">
        {statuses.map((s) => <div key={s.id} className={`stat-pill tone-${s.tone}`}><Icon name={s.icon} size={16} /> {s.label} <b>{counts[s.id] || 0}</b></div>)}
      </div>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>{mode === "staff" ? "Staff member" : "Student"}</th>{mode !== "staff" && <th>Admission no.</th>}<th>Mark</th></tr></thead>
        <tbody>
          {mode === "staff" && (staff || []).map((s) => (
            <tr key={s.userId}><td>{s.name} <span className="muted small">{s.role}</span></td><td>
              <Seg options={STAFF_STATUS} value={s.status} onChange={(v) => setStaffRow(s.userId, v)} /></td></tr>
          ))}
          {mode !== "staff" && (rows || []).map((r) => (
            <tr key={r.studentId}><td>{r.name}</td><td className="muted">{r.admissionNo}</td>
              <td><Seg options={STATUS} value={r.status} onChange={(v) => setRow(r.studentId, v)} /></td></tr>
          ))}
          {mode === "subject" && !subjectId && <tr><td colSpan={3} className="muted">Choose a subject to mark its period.</td></tr>}
          {list?.length === 0 && <tr><td colSpan={3} className="muted">No students in this class yet.</td></tr>}
        </tbody>
      </table></div>
      <p className="muted small">Recording for {fmtDate(date)}. Leave a row blank to skip that person.</p>
    </div>
  );
}

function Seg({ options, value, onChange }) {
  return (
    <div className="seg" role="radiogroup">
      {options.map((o) => (
        <button type="button" key={o.id} role="radio" aria-checked={value === o.id} className={`seg-btn tone-${o.tone} ${value === o.id ? "on" : ""}`} onClick={() => onChange(o.id)}>
          <Icon name={o.icon} size={14} /> {o.label}
        </button>
      ))}
    </div>
  );
}
