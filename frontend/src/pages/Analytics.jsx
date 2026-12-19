import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import apiClient from "../apiClient";
import { BarChart, Donut, LineChart } from "../components/Charts";
import Icon from "../components/Icon";
import { ErrorBox, StatCard } from "../components/ui";
import { errorText, fmtDate } from "../format";

const pct = (v) => (v == null ? "—" : `${v}%`);
const Card = ({ title, icon = "dashboard", children, wide }) => (
  <section className={`card chart-card ${wide ? "wide" : ""}`}><h3><Icon name={icon} size={18} /> {title}</h3>{children}</section>
);
const STATUS_TONE = { PRESENT: "ok", LATE: "warn", ABSENT: "bad", EXCUSED: "info" };
const Chip = ({ status }) => status ? <span className={`chip chip-${STATUS_TONE[status] || "muted"}`}>{status.toLowerCase()}</span> : <span className="chip chip-muted">not marked</span>;

/** Headmaster: the whole school's attendance, performance, discipline and staff, at a glance. */
export function HeadAnalytics() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get("/dashboards/head").then((r) => setD(r.data)).catch((e) => setError(errorText(e))); }, []);
  if (error) return <ErrorBox message={error} />;
  if (!d) return <p className="muted">Loading analytics…</p>;
  const k = d.kpis;
  return (
    <section className="analytics">
      <h2>School performance · {d.term.name}</h2>
      <div className="stats">
        <StatCard label="Attendance today" value={pct(k.attendanceToday)} />
        <StatCard label="Registers marked today" value={`${k.registersMarked} of ${k.classes}`} />
        <StatCard label="Attendance this term" value={pct(k.attendanceTerm)} />
        <StatCard label="Staff present today" value={`${k.staffPresentToday} of ${k.staffTotal}`} />
        <StatCard label="Offences this term" value={k.offencesTerm} />
        <StatCard label="Students" value={k.students} />
      </div>
      <div className="grid-2">
        <Card title="Attendance trend, weekly (%)" icon="check" wide><LineChart data={d.trend.map((x) => ({ label: x.weekStart, value: x.pct }))} /></Card>
        <Card title="Attendance by class, this term (%)" icon="check"><BarChart data={d.classes.map((c) => ({ label: c.className, value: c.termAttendancePct ?? 0 }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Results by class (%)" icon="grad"><BarChart data={d.classes.map((c) => ({ label: c.className, value: c.resultsPct ?? 0 }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Assignments by class (%)" icon="book"><BarChart data={d.classes.map((c) => ({ label: c.className, value: c.assignmentPct ?? 0 }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Results by subject (%)" icon="grad"><BarChart data={d.subjects.filter((s) => s.resultsPct != null).map((s) => ({ label: s.subject, value: s.resultsPct }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Lesson attendance by subject (%)" icon="check"><BarChart data={d.subjects.filter((s) => s.attendancePct != null).map((s) => ({ label: s.subject, value: s.attendancePct }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Offences by type" icon="alert">{d.offencesByType.length ? <Donut parts={d.offencesByType} /> : <p className="muted">No offences this term.</p>}</Card>
        <Card title="Staff attendance today" icon="users"><Donut parts={d.staffToday} /></Card>
      </div>
      <h3>Registers today</h3>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Class</th><th>Register</th><th>Marked by</th><th className="num">Present today</th><th className="num">Offences</th></tr></thead>
        <tbody>{d.classes.map((c) => (
          <tr key={c.classId}><td>{c.className}</td><td><Chip status={c.markedToday ? "PRESENT" : null} /></td><td className="muted">{c.markedBy || "—"}</td>
            <td className="num">{pct(c.todayPct)}</td><td className="num">{c.offences}{c.seriousOffences ? <span className="text-red"> ({c.seriousOffences} serious)</span> : ""}</td></tr>
        ))}</tbody>
      </table></div>
      <div className="grid-2">
        <Card title="Best performing students" icon="check"><RankTable rows={d.top} /></Card>
        <Card title="Students needing special attention" icon="alert"><RankTable rows={d.needsAttention} /></Card>
      </div>
    </section>
  );
}

function RankTable({ rows }) {
  if (!rows.length) return <p className="muted">Not enough data yet. Record registers and assignments to see this.</p>;
  return (
    <div className="table-wrap"><table className="data-table plain">
      <thead><tr><th>Student</th><th>Class</th><th className="num">Attendance</th><th className="num">Assignments</th><th className="num">Overall</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.studentId}><td>{r.name}</td><td>{r.className}</td><td className="num">{pct(r.attendancePct)}</td><td className="num">{pct(r.assignmentPct)}</td><td className="num"><strong>{pct(r.overall)}</strong></td></tr>)}</tbody>
    </table></div>
  );
}

/** Class teacher: today's register, the class's attendance trend, subject attendance, assignments and standing. */
export function ClassAnalytics({ classId }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!classId) return;
    apiClient.get("/dashboards/class", { params: { class_id: classId } }).then((r) => setD(r.data)).catch((e) => setError(errorText(e)));
  }, [classId]);
  if (error) return <ErrorBox message={error} />;
  if (!d) return <p className="muted">Loading class analytics…</p>;
  const rt = d.registerToday;
  return (
    <section className="analytics">
      <h2>{d.className} · {d.term.name}</h2>
      <div className="stats">
        <StatCard label="Today's register" value={rt.marked ? "Marked" : "Not marked yet"} />
        <StatCard label="Attendance today" value={pct(rt.pct)} />
        <StatCard label="Attendance this term" value={pct(d.kpis.termAttendance)} />
        <StatCard label="Students" value={d.kpis.students} />
        <StatCard label="Offences this term" value={d.kpis.offences} />
      </div>
      {!rt.marked && <div className="alert alert-warn">Today's register has not been marked. <Link to="/attendance">Mark the register</Link></div>}
      <div className="grid-2">
        <Card title="Register today" icon="check" wide>
          <div className="roster">{d.roster.map((r) => <div key={r.studentId} className="roster-row"><span>{r.name}</span><Chip status={r.status} /></div>)}</div>
          {rt.marked && <p className="muted small">Marked by {rt.markedBy}. Present or late: {pct(rt.pct)}.</p>}
        </Card>
        <Card title="Attendance trend, weekly (%)" icon="check"><LineChart data={d.trend.map((x) => ({ label: x.weekStart, value: x.pct }))} /></Card>
        <Card title="Lesson attendance by subject (%)" icon="book"><BarChart data={d.subjects.filter((s) => s.pct != null).map((s) => ({ label: s.subject, value: s.pct }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
        <Card title="Assignment performance over time (%)" icon="book"><LineChart data={d.assignments.map((a) => ({ label: a.label, value: a.pct }))} /></Card>
        <Card title="Offences by type" icon="alert">{d.offencesByType.length ? <Donut parts={d.offencesByType} /> : <p className="muted">No offences this term.</p>}</Card>
      </div>
      <div className="grid-2">
        <Card title="Best performing students" icon="check"><RankTable rows={d.best} /></Card>
        <Card title="Students needing special attention" icon="alert"><RankTable rows={d.needsAttention} /></Card>
      </div>
    </section>
  );
}

/** Subject teacher: each class and subject they teach, with lesson attendance, assignments, results and standing. */
export function SubjectAnalytics() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get("/dashboards/subject").then((r) => setD(r.data)).catch((e) => setError(errorText(e))); }, []);
  if (error) return <ErrorBox message={error} />;
  if (!d) return <p className="muted">Loading your subjects…</p>;
  if (d.allocations.length === 0) return null;
  return (
    <section className="analytics">
      <h2>My subjects · {d.term.name}</h2>
      {d.allocations.map((a) => (
        <div key={a.classId + a.subjectId} className="card spaced">
          <div className="card-head"><h3 style={{ margin: 0 }}>{a.subjectName} · {a.className}</h3>
            <span className="muted small">Lesson attendance {pct(a.attendancePct)} · Results {pct(a.resultsPct)}</span></div>
          <div className="grid-2">
            <Card title="Assignments over time (%)" icon="book"><LineChart data={a.assignments.map((x) => ({ label: x.label, value: x.pct }))} /></Card>
            <Card title="Each student, overall (%)" icon="check"><BarChart data={a.students.filter((s) => s.overall != null).map((s) => ({ label: s.name.split(" ")[0], value: s.overall }))} labelKey="label" valueKey="value" max={100} unit="%" /></Card>
          </div>
          <div className="grid-2">
            <Card title="Best in this subject" icon="check"><RankTable rows={a.best} /></Card>
            <Card title="Needs attention in this subject" icon="alert"><RankTable rows={a.needsAttention} /></Card>
          </div>
        </div>
      ))}
    </section>
  );
}
