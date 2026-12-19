import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

/** Weekly (or any-interval) assignments set by subject teachers, with scores entered against each one. */
export default function AssignmentsPage() {
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [terms, setTerms] = useState([]);
  const [f, setF] = useState({ classId: "", subjectId: "", termId: "" });
  const [list, setList] = useState([]);
  const [open, setOpen] = useState(null);
  const [draft, setDraft] = useState({ title: "", weekStart: new Date().toISOString().slice(0, 10), dueOn: "", maxScore: 10 });
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiClient.get("/classes").then((r) => { setClasses(r.data); if (r.data[0]) setF((x) => ({ ...x, classId: r.data[0].id })); });
    apiClient.get("/subjects").then((r) => setSubjects(r.data));
    apiClient.get("/terms").then((r) => { setTerms(r.data); const cur = r.data.find((t) => t.isCurrent) || r.data[0]; if (cur) setF((x) => ({ ...x, termId: cur.id })); });
  }, []);
  const load = () => { if (f.classId) apiClient.get("/assignments", { params: { class_id: f.classId, subject_id: f.subjectId || undefined, term_id: f.termId || undefined } }).then((r) => setList(r.data)).catch((e) => setError(errorText(e))); };
  useEffect(() => { load(); }, [f.classId, f.subjectId, f.termId]); // eslint-disable-line

  async function create(e) {
    e.preventDefault(); setError(""); setMsg("");
    try {
      await apiClient.post("/assignments", { class_id: f.classId, subject_id: f.subjectId, term_id: f.termId, title: draft.title, week_start: draft.weekStart, due_on: draft.dueOn || undefined, max_score: draft.maxScore });
      setDraft({ ...draft, title: "" }); setMsg("Assignment set."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function openOne(a) {
    const r = await apiClient.get(`/assignments/${a.id}`); setOpen(r.data);
  }
  async function saveScores() {
    setError(""); setMsg("");
    try {
      const r = await apiClient.put(`/assignments/${open.id}/scores`, { scores: open.rows.map((x) => ({ student_id: x.studentId, score: x.score === "" || x.score == null ? null : x.score, comment: x.comment || "" })) });
      setOpen(r.data); setMsg("Scores saved."); load();
    } catch (err) { setError(errorText(err)); }
  }
  const setRow = (sid, k, v) => setOpen({ ...open, rows: open.rows.map((x) => (x.studentId === sid ? { ...x, [k]: v } : x)) });

  return (
    <div className="page">
      <PageHeader title="Assignments" subtitle="Set work when it suits the subject, then record each student's mark. Results feed the class dashboard." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="filters">
        <label className="field"><span>Class</span><select value={f.classId} onChange={(e) => setF({ ...f, classId: e.target.value })}>{classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label className="field"><span>Subject</span><select value={f.subjectId} onChange={(e) => setF({ ...f, subjectId: e.target.value })}><option value="">All subjects</option>{subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label className="field"><span>Term</span><select value={f.termId} onChange={(e) => setF({ ...f, termId: e.target.value })}>{terms.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      </div>
      <form className="card form spaced" onSubmit={create}>
        <h3><Icon name="book" size={18} /> Set an assignment</h3>
        <div className="filters">
          <label className="field required" style={{ flex: 2 }}><span>Title</span><input value={draft.title} onChange={(e) => setDraft({ ...draft, title: e.target.value })} required /></label>
          <label className="field"><span>Week starting</span><input type="date" value={draft.weekStart} onChange={(e) => setDraft({ ...draft, weekStart: e.target.value })} required /></label>
          <label className="field"><span>Due</span><input type="date" value={draft.dueOn} onChange={(e) => setDraft({ ...draft, dueOn: e.target.value })} /></label>
          <label className="field"><span>Out of</span><input type="number" min="1" value={draft.maxScore} onChange={(e) => setDraft({ ...draft, maxScore: e.target.value })} /></label>
        </div>
        <div className="form-actions"><button className="primary" disabled={!f.subjectId}><Icon name="plus" size={16} /> Set assignment</button></div>
        {!f.subjectId && <p className="muted small">Choose a subject above to set an assignment for it.</p>}
      </form>
      <div className="stack">
        {list.map((a) => (
          <div key={a.id} className="card spaced" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <div><strong>{a.title}</strong><div className="muted small">{a.subjectName} · week of {fmtDate(a.weekStart)}{a.dueOn ? ` · due ${fmtDate(a.dueOn)}` : ""} · out of {a.maxScore}</div></div>
            <ActionButton icon="edit" label={open?.id === a.id ? "Close" : "Enter scores"} onClick={() => (open?.id === a.id ? setOpen(null) : openOne(a))} />
          </div>
        ))}
        {list.length === 0 && <p className="muted">No assignments for this selection yet.</p>}
      </div>
      {open && (
        <div className="card spaced">
          <h3>{open.title} · scores</h3>
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Student</th><th>Score (out of {open.maxScore})</th><th>Comment</th></tr></thead>
            <tbody>{open.rows.map((r) => (
              <tr key={r.studentId}><td>{r.name}</td>
                <td><input className="score-input" type="number" min="0" step="0.5" max={open.maxScore} value={r.score ?? ""} onChange={(e) => setRow(r.studentId, "score", e.target.value)} /></td>
                <td><input value={r.comment || ""} onChange={(e) => setRow(r.studentId, "comment", e.target.value)} /></td></tr>
            ))}</tbody>
          </table></div>
          <div className="form-actions"><button className="primary" onClick={saveScores}><Icon name="check" size={16} /> Save scores</button></div>
        </div>
      )}
    </div>
  );
}
