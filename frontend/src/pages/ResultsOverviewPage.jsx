import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Headmaster / admin: where every class stands in the results process for a term. */
export default function ResultsOverviewPage() {
  const [terms, setTerms] = useState([]);
  const [termId, setTermId] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => { apiClient.get("/terms").then((r) => setTerms(r.data)); }, []);
  useEffect(() => {
    let stale = false;
    apiClient.get("/results-overview", { params: termId ? { termId } : {} })
      .then((r) => { if (!stale) { setData(r.data); if (!termId && r.data.term) setTermId(r.data.term.id); } })
      .catch((e) => { if (!stale) setError(errorText(e)); });
    return () => { stale = true; };
  }, [termId]);

  return (
    <div className="page">
      <PageHeader title="Results overview" subtitle="Each class moves from subject teachers, to the class teacher, to you." />
      <div className="filters">
        <select aria-label="Term" value={termId} onChange={(e) => setTermId(e.target.value)}>
          {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
        </select>
      </div>
      <ErrorBox message={error} />
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Class</th><th>Class teacher</th><th>Subjects</th><th>Status</th><th /></tr></thead>
          <tbody>
            {data?.classes.map((c) => (
              <tr key={c.classId}>
                <td>{c.className}</td>
                <td>{c.classTeacherName || "—"}</td>
                <td>{c.subjectsTotal}</td>
                <td><Badge status={c.status} /></td>
                <td className="actions-col">
                  {data.term && c.subjectsTotal > 0 && <Link to={`/results/review/${c.classId}/${data.term.id}`}>{c.status === "COMPILED" ? "Review" : "View"}</Link>}
                </td>
              </tr>
            ))}
            {data && data.classes.length === 0 && <tr><td colSpan={5} className="muted">No classes yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
