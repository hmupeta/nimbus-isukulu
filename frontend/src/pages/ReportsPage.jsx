import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { BarChart, Donut } from "../components/Charts";
import { ErrorBox, PageHeader, StatCard } from "../components/ui";
import { errorText } from "../format";

/** Dashboard: offences by class and by type, attendance and assignments by class. Head teacher sees all; class teacher sees her classes. */
export default function ReportsPage() {
  const [r, setR] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiClient.get("/dashboards/reports").then((x) => setR(x.data)).catch((e) => setError(errorText(e))); }, []);
  if (!r) return <div className="page"><ErrorBox message={error} /></div>;
  return (
    <div className="page">
      <PageHeader title="Dashboard reports" subtitle={`${r.term.name} · ${r.scope === "school" ? "whole school" : "your classes"}`} />
      <ErrorBox message={error} />
      <div className="stats">
        <StatCard label="Offences recorded" value={r.totals.offences} />
        <StatCard label="Students" value={r.totals.students} />
        <StatCard label="Classes" value={r.classes.length} />
      </div>
      <div className="grid-2">
        <section className="card chart-card"><h3><Icon name="alert" size={18} /> Offences by class</h3>
          <BarChart data={r.offencesByClass} labelKey="className" valueKey="offences" /></section>
        <section className="card chart-card"><h3><Icon name="alert" size={18} /> Offences by type</h3>
          {r.offencesByType.length ? <Donut parts={r.offencesByType.map((x) => ({ label: x.offence, value: x.count }))} /> : <p className="muted">No offences this term.</p>}</section>
        <section className="card chart-card"><h3><Icon name="check" size={18} /> Attendance by class (%)</h3>
          <BarChart data={r.classes.map((c) => ({ label: c.className, value: c.attendancePct ?? 0 }))} labelKey="label" valueKey="value" max={100} unit="%" /></section>
        <section className="card chart-card"><h3><Icon name="book" size={18} /> Assignment average by class (%)</h3>
          <BarChart data={r.classes.map((c) => ({ label: c.className, value: c.assignmentPct ?? 0 }))} labelKey="label" valueKey="value" max={100} unit="%" /></section>
      </div>
      <h2>Class summary</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Class</th><th>Students</th><th>Attendance</th><th>Assignments</th><th>Offences</th><th>Serious</th></tr></thead>
        <tbody>{r.classes.map((c) => (
          <tr key={c.classId}><td>{c.className}</td><td>{c.students}</td>
            <td>{c.attendancePct != null ? `${c.attendancePct}%` : "—"}</td><td>{c.assignmentPct != null ? `${c.assignmentPct}%` : "—"}</td>
            <td>{c.offences}</td><td className={c.seriousOffences ? "text-red" : ""}>{c.seriousOffences}</td></tr>
        ))}</tbody>
      </table></div>
    </div>
  );
}
