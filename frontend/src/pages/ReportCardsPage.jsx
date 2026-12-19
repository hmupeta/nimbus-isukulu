import Icon from "../components/Icon";
import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { download } from "../download";
import { errorText } from "../format";

/** Print report cards for a class: one student, or the whole class in a single PDF. */
export default function ReportCardsPage({ me }) {
  const isTeacher = me.role === "TEACHER";
  const [classes, setClasses] = useState(isTeacher ? me.classTeacherOf : []);
  const [terms, setTerms] = useState([]);
  const [classId, setClassId] = useState(isTeacher ? me.classTeacherOf[0]?.id || "" : "");
  const [termId, setTermId] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    if (!isTeacher) apiClient.get("/classes").then((r) => { setClasses(r.data); setClassId(r.data[0]?.id || ""); });
    apiClient.get("/terms").then((r) => { setTerms(r.data); setTermId((r.data.find((t) => t.isCurrent) || r.data[0])?.id || ""); });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!classId || !termId) return;
    setError("");
    let stale = false;
    apiClient.get("/report-cards/list", { params: { classId, termId } })
      .then((r) => { if (!stale) setData(r.data); })
      .catch((e) => { if (!stale) { setError(errorText(e)); setData(null); } });
    return () => { stale = true; };
  }, [classId, termId]);

  async function get(key, url, params, name) {
    setBusy(key); setError("");
    try { await download(url, params, name); } catch (e) { setError(errorText(e)); } finally { setBusy(""); }
  }
  const any = data?.students.some((s) => s.hasResults);

  return (
    <div className="page">
      <PageHeader title="Report cards" subtitle="Printable PDFs built from approved results only." />
      <div className="filters">
        <select aria-label="Class" value={classId} onChange={(e) => setClassId(e.target.value)}>
          {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select aria-label="Term" value={termId} onChange={(e) => setTermId(e.target.value)}>
          {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
        </select>
        {data && <Badge status={data.status} />}
        {data && <button className="primary" disabled={!any || !!busy} onClick={() => get("class", "/report-cards/class", { classId, termId }, `report-cards-${data.className}-${data.termName}.pdf`)}>Download whole class (PDF)</button>}
      </div>
      <ErrorBox message={error} />
      {data && !any && <InfoBox message="Report cards can be printed once the headmaster has approved this class's results for the term." />}
      {data && (
        <div className="table-wrap"><table className="data-table">
          <thead><tr><th>Admission no.</th><th>Student</th><th>Approved results</th><th /></tr></thead>
          <tbody>
            {data.students.map((s) => (
              <tr key={s.id}><td>{s.admissionNo}</td><td>{s.name}</td><td>{s.hasResults ? "Yes" : "No"}</td>
                <td className="actions-col"><button className="link" disabled={!s.hasResults || !!busy}
                  onClick={() => get(s.id, `/report-cards/student/${s.id}`, { termId }, `report-card-${s.admissionNo}.pdf`)}><Icon name="download" size={14} /> PDF</button></td></tr>
            ))}
            {data.students.length === 0 && <tr><td colSpan={4} className="muted">No active students in this class.</td></tr>}
          </tbody>
        </table></div>
      )}
    </div>
  );
}
