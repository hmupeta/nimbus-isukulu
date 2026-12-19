import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Subject teacher: enter scores for one class + subject + term, then submit to the class teacher. */
export default function ResultsEntryPage({ me }) {
  const [params] = useSearchParams();
  const first = me.teaching[0];
  const [sel, setSel] = useState({
    classId: params.get("classId") || first?.classId || "",
    subjectId: params.get("subjectId") || first?.subjectId || "",
  });
  const [terms, setTerms] = useState([]);
  const [termId, setTermId] = useState(params.get("termId") || "");
  const [data, setData] = useState(null);
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiClient.get("/terms").then((r) => {
      setTerms(r.data);
      if (!termId) setTermId((r.data.find((t) => t.isCurrent) || r.data[0])?.id || "");
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const query = { classId: sel.classId, subjectId: sel.subjectId, termId };

  useEffect(() => {
    if (!sel.classId || !sel.subjectId || !termId) return;
    setMessage(""); setError("");
    let stale = false;
    apiClient.get("/gradebook", { params: query })
      .then((r) => { if (!stale) { setData(r.data); setRows(r.data.rows); } })
      .catch((e) => { if (!stale) { setError(errorText(e)); setData(null); setRows([]); } });
    return () => { stale = true; };
  }, [sel.classId, sel.subjectId, termId]); // eslint-disable-line react-hooks/exhaustive-deps

  const edit = (i, field, v) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [field]: v } : r)));
  const body = () => ({ ...query, rows: rows.map((r) => ({ studentId: r.studentId, score: r.score === "" ? null : r.score, comment: r.comment })) });

  async function save() {
    setBusy(true); setError(""); setMessage("");
    try {
      const r = await apiClient.put("/gradebook", body());
      setData(r.data); setRows(r.data.rows); setMessage("Saved. You can keep editing until you submit.");
      return true;
    } catch (e) { setError(errorText(e)); return false; } finally { setBusy(false); }
  }

  async function submit() {
    if (!window.confirm("Submit these results to the class teacher? You will not be able to edit them unless they are returned.")) return;
    if (!(await save())) return;
    setBusy(true); setMessage("");
    try {
      const r = await apiClient.post("/gradebook/submit", query);
      setData(r.data); setRows(r.data.rows); setMessage("Submitted to the class teacher.");
    } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  }

  if (me.teaching.length === 0) {
    return <div className="page"><PageHeader title="Enter results" /><InfoBox message="You have not been assigned any subjects yet. Please ask the school admin." /></div>;
  }

  const pairValue = `${sel.classId}|${sel.subjectId}`;
  return (
    <div className="page">
      <PageHeader title="Enter results" subtitle="Enter a score for every student, then submit to the class teacher." />
      <div className="filters">
        <select aria-label="Class and subject" value={pairValue}
          onChange={(e) => { const [classId, subjectId] = e.target.value.split("|"); setSel({ classId, subjectId }); }}>
          {me.teaching.map((t) => <option key={t.classId + t.subjectId} value={`${t.classId}|${t.subjectId}`}>{t.subjectName} — {t.className}</option>)}
        </select>
        <select aria-label="Term" value={termId} onChange={(e) => setTermId(e.target.value)}>
          {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
        </select>
        {data && <Badge status={data.status} />}
      </div>

      <ErrorBox message={error} />
      <InfoBox message={message} tone="success" />
      {data?.returnReason && <InfoBox tone="warn" message={`Returned for fixes: ${data.returnReason}`} />}
      {data && !data.canEdit && data.status !== "NOT_STARTED" && (
        <InfoBox message="These results are locked because they have moved on to the next stage." />
      )}

      {data && (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Admission no.</th><th>Student</th><th>Score (0–100)</th><th>Comment</th></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.studentId}>
                    <td>{r.admissionNo}</td>
                    <td>{r.studentName}</td>
                    <td>
                      <input type="number" min="0" max="100" step="0.5" className="score-input" disabled={!data.canEdit}
                        aria-label={`Score for ${r.studentName}`} value={r.score ?? ""} onChange={(e) => edit(i, "score", e.target.value)} />
                    </td>
                    <td>
                      <input disabled={!data.canEdit} aria-label={`Comment for ${r.studentName}`} value={r.comment ?? ""}
                        onChange={(e) => edit(i, "comment", e.target.value)} />
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={4} className="muted">This class has no active students.</td></tr>}
              </tbody>
            </table>
          </div>
          {data.canEdit && (
            <div className="form-actions">
              <button disabled={busy} onClick={save}>Save draft</button>
              <button className="primary" disabled={busy} onClick={submit}>Submit to class teacher</button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
