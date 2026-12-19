import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import apiClient from "../apiClient";
import ResultsMatrix from "../components/ResultsMatrix";
import { Badge, ErrorBox, InfoBox, Modal, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Class teacher: see every subject for the class, fix or return, then compile for the headmaster. */
export default function CompilePage({ me }) {
  const [params] = useSearchParams();
  const [classId, setClassId] = useState(params.get("classId") || me.classTeacherOf[0]?.id || "");
  const [terms, setTerms] = useState([]);
  const [termId, setTermId] = useState(params.get("termId") || "");
  const [m, setM] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [returning, setReturning] = useState(null);
  const [busy, setBusy] = useState(false);
  const reqRef = useRef(0);

  useEffect(() => {
    apiClient.get("/terms").then((r) => {
      setTerms(r.data);
      if (!termId) setTermId((r.data.find((t) => t.isCurrent) || r.data[0])?.id || "");
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const load = () => {
    if (!classId || !termId) return;
    const id = ++reqRef.current;
    apiClient.get("/compile", { params: { classId, termId } })
      .then((r) => { if (id === reqRef.current) { setM(r.data); setError(""); } })
      .catch((e) => { if (id === reqRef.current) { setError(errorText(e)); setM(null); } });
  };
  useEffect(() => { load(); }, [classId, termId]); // eslint-disable-line react-hooks/exhaustive-deps

  async function act(fn, ok) {
    setBusy(true); setError(""); setMessage("");
    try { const r = await fn(); if (r?.data?.subjects) setM(r.data); if (ok) setMessage(ok); }
    catch (e) { setError(errorText(e)); load(); }
    finally { setBusy(false); }
  }

  const adjust = (resultId, score) => act(async () => { await apiClient.patch(`/results/${resultId}`, { score }); return apiClient.get("/compile", { params: { classId, termId } }); }, "Score updated.");
  const doReturn = () => act(async () => {
    const r = await apiClient.post("/compile/return", { classId, termId, subjectId: returning.id, reason: returning.reason });
    setReturning(null); return r;
  }, "Sent back to the subject teacher.");
  const compile = () => {
    if (!window.confirm("Compile this class and send it to the headmaster? You will not be able to change scores afterwards unless it is returned.")) return;
    act(() => apiClient.post("/compile/submit", { classId, termId }), "Compiled and sent to the headmaster.");
  };

  if (me.classTeacherOf.length === 0) {
    return <div className="page"><PageHeader title="Compile class results" /><InfoBox message="You are not the class teacher of any class." /></div>;
  }

  return (
    <div className="page">
      <PageHeader title="Compile class results" subtitle="Check every subject, then send the whole class to the headmaster." />
      <div className="filters">
        <select aria-label="Class" value={classId} onChange={(e) => setClassId(e.target.value)}>
          {me.classTeacherOf.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select aria-label="Term" value={termId} onChange={(e) => setTermId(e.target.value)}>
          {terms.map((t) => <option key={t.id} value={t.id}>{t.name} {t.academicYearName}</option>)}
        </select>
        {m && <Badge status={m.status} />}
      </div>

      <ErrorBox message={error} />
      <InfoBox message={message} tone="success" />
      {m?.notes.map((n) => <InfoBox key={n.subject} tone="warn" message={`${n.subject}: ${n.reason}`} />)}

      {m && (
        <>
          <ResultsMatrix m={m} onAdjust={m.canAdjust ? adjust : null} onReturn={m.canAdjust ? (s) => setReturning({ id: s.id, name: s.name, reason: "" }) : null} />
          <div className="form-actions">
            <button className="primary" disabled={busy || !m.canCompile} onClick={compile}>Compile and send to headmaster</button>
          </div>
          {!m.canCompile && m.status !== "COMPILED" && m.status !== "APPROVED" && (
            <p className="muted">You can compile once every subject has been submitted by its teacher.</p>
          )}
          {m.status === "COMPILED" && <InfoBox message="Compiled. Waiting for the headmaster to approve." />}
          {m.status === "APPROVED" && <InfoBox tone="success" message="Approved by the headmaster. Parents can now see these results." />}
        </>
      )}

      {returning && (
        <Modal title={`Return ${returning.name} to its teacher`} onClose={() => setReturning(null)}>
          <label className="field required"><span>What needs fixing?</span>
            <textarea value={returning.reason} onChange={(e) => setReturning({ ...returning, reason: e.target.value })} />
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
