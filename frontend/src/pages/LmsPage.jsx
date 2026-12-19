import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Courses for the class and subject you teach: lessons, quizzes with scoring, and each student's progress. */
export default function LmsPage({ me }) {
  const [courses, setCourses] = useState([]);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [newCourse, setNewCourse] = useState(null);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const load = () => apiClient.get("/lms/courses").then((r) => setCourses(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/classes").then((r) => setClasses(r.data)); apiClient.get("/subjects").then((r) => setSubjects(r.data)); }, []); // eslint-disable-line
  async function create(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/lms/courses", newCourse); setNewCourse(null); setMsg("Course created. Add lessons, then publish it."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="page">
      <PageHeader title="Learning" subtitle="Courses for your classes: lessons, quizzes, and progress. Students do not have logins yet, so you record their work in class.">
        <ActionButton icon="plus" label="New course" tone="primary" onClick={() => setNewCourse({ name: "", class_id: "", subject_id: "" })} />
      </PageHeader>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="card-grid">{courses.map((c) => (
        <div key={c.id} className="card route-card">
          <div className="card-head"><h3 style={{ margin: 0 }}><Icon name="grad" size={18} /> {c.name}</h3><span className={`chip ${c.published ? "chip-ok" : "chip-muted"}`}>{c.published ? "published" : "draft"}</span></div>
          <div className="muted small">{c.subject} · {c.className} · {c.lessons} lessons · {c.quizzes} quizzes</div>
          <ActionButton icon="eye" label="Open course" onClick={() => setOpen(c)} />
        </div>
      ))}{courses.length === 0 && <p className="muted">No courses yet. You can create courses for the class and subject you teach.</p>}</div>
      {open && <CourseView course={open} onChanged={load} setError={setError} setMsg={setMsg} onClose={() => setOpen(null)} />}
      {newCourse && (
        <Modal title="New course" onClose={() => setNewCourse(null)}>
          <form className="form" onSubmit={create}>
            <label className="field required"><span>Course name</span><input value={newCourse.name} onChange={(e) => setNewCourse({ ...newCourse, name: e.target.value })} required /></label>
            <label className="field required"><span>Class</span><select value={newCourse.class_id} onChange={(e) => setNewCourse({ ...newCourse, class_id: e.target.value })} required><option value="">Choose…</option>{classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            <label className="field required"><span>Subject</span><select value={newCourse.subject_id} onChange={(e) => setNewCourse({ ...newCourse, subject_id: e.target.value })} required><option value="">Choose…</option>{subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
            <div className="form-actions"><button type="button" onClick={() => setNewCourse(null)}>Cancel</button><button className="primary">Create</button></div>
          </form>
        </Modal>
      )}
    </div>
  );
}

function CourseView({ course, onChanged, setError, setMsg, onClose }) {
  const [d, setD] = useState(null);
  const [prog, setProg] = useState(null);
  const [lesson, setLesson] = useState({ title: "", content: "", link: "" });
  const [quiz, setQuiz] = useState({ title: "Quiz", passMark: 60, text: "" });
  const [att, setAtt] = useState({ quizId: "", studentId: "", answers: "" });
  const [students, setStudents] = useState([]);
  const load = () => apiClient.get(`/lms/courses/${course.id}`).then((r) => setD(r.data)).catch((e) => setError(errorText(e)));
  const loadProg = () => apiClient.get(`/lms/courses/${course.id}/progress`).then((r) => setProg(r.data)).catch(() => setProg(null));
  useEffect(() => { load(); loadProg(); apiClient.get("/students", { params: { classId: course.classId } }).then((r) => setStudents(r.data)).catch(() => {}); }, [course.id]); // eslint-disable-line
  if (!d) return null;
  async function run(fn, ok) { setError(""); setMsg(""); try { await fn(); setMsg(ok); load(); loadProg(); onChanged(); } catch (err) { setError(errorText(err)); } }
  const addQuestion = () => {
    const parts = quiz.text.split("|").map((x) => x.trim());
    if (parts.length < 4) { setError("Write a question as: question | option | option | … | number of the correct option (1 = first)"); return; }
    const correct = parseInt(parts[parts.length - 1], 10) - 1;
    const q = { text: parts[0], options: parts.slice(1, -1), correct_index: correct };
    setD({ ...d, pending: [...(d.pending || []), q] }); setQuiz({ ...quiz, text: "" });
  };
  return (
    <Modal title={d.name} onClose={onClose}>
      <div className="form-actions" style={{ justifyContent: "flex-start" }}>
        <ActionButton icon={d.published ? "ban" : "check"} label={d.published ? "Unpublish" : "Publish"} tone="primary" onClick={() => run(() => apiClient.patch(`/lms/courses/${course.id}`, { published: !d.published }), d.published ? "Unpublished." : "Published. Students and parents can now see it.")} />
      </div>
      <h3>Lessons</h3>
      <ol className="plain">{d.lessons.map((l) => <li key={l.id}><strong>{l.title}</strong>{l.content && <div className="small muted">{l.content}</div>}</li>)}</ol>
      <form className="filters" onSubmit={(e) => { e.preventDefault(); run(() => apiClient.post(`/lms/courses/${course.id}/lessons`, lesson), "Lesson added."); setLesson({ title: "", content: "", link: "" }); }}>
        <input placeholder="Lesson title" value={lesson.title} onChange={(e) => setLesson({ ...lesson, title: e.target.value })} required />
        <input placeholder="What to read or do" value={lesson.content} onChange={(e) => setLesson({ ...lesson, content: e.target.value })} />
        <button>Add lesson</button>
      </form>
      <h3>Quizzes</h3>
      {d.quizzes.map((q) => <div key={q.id} className="small">{q.title} · {q.questions.length} questions · pass at {q.passMark}%</div>)}
      <div className="card" style={{ marginTop: 8 }}>
        <div className="small muted">Add a question as: <code>question | option | option | option | correct option number</code></div>
        <input placeholder="Quiz title" value={quiz.title} onChange={(e) => setQuiz({ ...quiz, title: e.target.value })} />
        <input placeholder="e.g. 1/2 + 1/2 = ? | 1/4 | 1 | 2 | 2" value={quiz.text} onChange={(e) => setQuiz({ ...quiz, text: e.target.value })} />
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <button type="button" onClick={addQuestion}>Add question</button>
          <button type="button" className="primary" disabled={!d.pending?.length} onClick={() => { run(() => apiClient.post(`/lms/courses/${course.id}/quizzes`, { title: quiz.title, pass_mark: quiz.passMark, questions: d.pending }), "Quiz saved."); setD({ ...d, pending: [] }); }}>Save quiz ({d.pending?.length || 0})</button>
        </div>
      </div>
      <h3>Record a quiz attempt</h3>
      <form className="filters" onSubmit={(e) => { e.preventDefault(); run(() => apiClient.post(`/lms/quizzes/${att.quizId}/attempts`, { studentId: att.studentId, answers: att.answers.split(",").map((x) => parseInt(x.trim(), 10) - 1) }), "Attempt recorded and scored."); setAtt({ ...att, answers: "" }); }}>
        <select value={att.quizId} onChange={(e) => setAtt({ ...att, quizId: e.target.value })} required><option value="">Quiz…</option>{d.quizzes.map((q) => <option key={q.id} value={q.id}>{q.title}</option>)}</select>
        <select value={att.studentId} onChange={(e) => setAtt({ ...att, studentId: e.target.value })} required><option value="">Student…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select>
        <input placeholder="Answers 1,2,1,3…" value={att.answers} onChange={(e) => setAtt({ ...att, answers: e.target.value })} required />
        <button>Record</button>
      </form>
      <h3>Progress</h3>
      {prog && prog.needHelp.length > 0 && <div className="alert alert-warn">Needs help: {prog.needHelp.join(", ")}</div>}
      {prog && <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Student</th><th>Lessons</th><th>Quiz average</th><th>Status</th></tr></thead>
        <tbody>{prog.students.map((r) => (
          <tr key={r.studentId}><td>{r.name}</td><td>{r.lessonsDone} of {r.lessonsTotal}</td><td>{r.quizAverage != null ? `${r.quizAverage}%` : "—"}</td>
            <td><span className={`chip ${r.status === "needs help" ? "chip-bad" : r.status === "on track" ? "chip-ok" : "chip-muted"}`}>{r.status}</span></td></tr>
        ))}</tbody></table></div>}
    </Modal>
  );
}
