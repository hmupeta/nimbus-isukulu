import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../apiClient";
import ResultsMatrix from "../components/ResultsMatrix";
import { Badge, ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Headmaster: review a compiled class and approve (release to parents) or return it. Admin: read only. */
export default function ReviewPage() {
  const { classId, termId } = useParams();
  const [m, setM] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [returning, setReturning] = useState(null);

  const load = () => apiClient.get("/compile", { params: { classId, termId } })
    .then((r) => { setM(r.data); setError(""); }).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, [classId, termId]); // eslint-disable-line react-hooks/exhaustive-deps

  async function act(fn, ok) {
    setError(""); setMessage("");
    try { const r = await fn(); setM(r.data); setMessage(ok); } catch (e) { setError(errorText(e)); }
  }
  const approve = () => {
    if (!window.confirm("Approve these results? Parents will be able to see them immediately.")) return;
    act(() => apiClient.post("/approval/approve", { classId, termId }), "Approved. Parents can now see these results.");
  };
  const doReturn = () => act(async () => { const r = await apiClient.post("/approval/return", { classId, termId, reason: returning.reason }); setReturning(null); return r; },
    "Returned to the class teacher.");

  return (
    <div className="page">
      <PageHeader title={m ? `Results review: ${m.className}` : "Results review"} subtitle={m ? `${m.termName} · class teacher: ${m.classTeacherName || "not set"}` : ""}>
        <Link className="btn" to="/results/overview">Back to overview</Link>
      </PageHeader>
      <ErrorBox message={error} />
      <InfoBox message={message} tone="success" />
      {m && (
        <>
          <div className="filters"><Badge status={m.status} /></div>
          {m.notes.map((n) => <InfoBox key={n.subject} tone="warn" message={`${n.subject}: ${n.reason}`} />)}
          <ResultsMatrix m={m} />
          <div className="form-actions">
            {m.canReturnToClassTeacher && <button onClick={() => setReturning({ reason: "" })}>Return to class teacher</button>}
            {m.canApprove && <button className="primary" onClick={approve}>Approve and release to parents</button>}
          </div>
          {!m.canApprove && m.status !== "APPROVED" && <p className="muted">Approval is available once the class teacher has compiled every subject.</p>}
        </>
      )}
      {returning && (
        <Modal title="Return to the class teacher" onClose={() => setReturning(null)}>
          <label className="field required"><span>What needs fixing?</span>
            <textarea value={returning.reason} onChange={(e) => setReturning({ reason: e.target.value })} />
          </label>
          <div className="form-actions">
            <button onClick={() => setReturning(null)}>Cancel</button>
            <button className="primary" disabled={!returning.reason.trim()} onClick={doReturn}>Return</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
