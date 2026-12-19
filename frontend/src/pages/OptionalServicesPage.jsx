import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ErrorBox, InfoBox, PageHeader, StatCard } from "../components/ui";
import { errorText, money } from "../format";

/** Optional fees (swimming, transport, music...). Only students who opt in are charged them. */
export default function OptionalServicesPage({ me }) {
  const [terms, setTerms] = useState([]);
  const [termId, setTermId] = useState("");
  const [items, setItems] = useState([]);
  const [itemId, setItemId] = useState("");
  const [data, setData] = useState(null);
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiClient.get("/terms").then((r) => { setTerms(r.data); const cur = r.data.find((t) => t.isCurrent) || r.data[0]; if (cur) setTermId(cur.id); })
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(() => {
    if (!termId) return;
    apiClient.get("/fees/optional-items", { params: { term_id: termId } }).then((r) => { setItems(r.data); setItemId(r.data[0]?.id || ""); }).catch((e) => setError(errorText(e)));
  }, [termId]);
  useEffect(() => {
    if (!itemId) { setData(null); return; }
    apiClient.get("/fees/opt-in-students", { params: { fee_item_id: itemId } }).then((r) => setData(r.data)).catch((e) => setError(errorText(e)));
  }, [itemId]);

  async function toggle(s) {
    setError(""); setMsg("");
    try {
      await apiClient.post("/fees/opt-ins", { studentId: s.studentId, feeItemId: itemId, optIn: !s.optedIn });
      setData({ ...data, students: data.students.map((x) => (x.studentId === s.studentId ? { ...x, optedIn: !s.optedIn } : x)) });
      setMsg(`${s.name} ${s.optedIn ? "opted out" : "opted in"}. ${s.optedIn ? "" : "The fee will be on the next invoice issued for them."}`);
      apiClient.get("/fees/optional-items", { params: { term_id: termId } }).then((r) => setItems(r.data));
    } catch (err) { setError(errorText(err)); }
  }
  const rows = (data?.students || []).filter((s) => !q || s.name.toLowerCase().includes(q.toLowerCase()));
  const item = items.find((i) => i.id === itemId);
  return (
    <div className="page">
      <PageHeader title="Optional services" subtitle="Swimming, transport, music and similar. A student is charged only once they have opted in." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="filters">
        <label className="field"><span>Term</span><select value={termId} onChange={(e) => setTermId(e.target.value)}>{terms.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        <label className="field"><span>Service</span><select value={itemId} onChange={(e) => setItemId(e.target.value)}>
          <option value="">Choose…</option>{items.map((i) => <option key={i.id} value={i.id}>{i.name} · {money(i.amount, me.currency)}</option>)}</select></label>
        <label className="field" style={{ flex: 1 }}><span>Find a student</span><input value={q} onChange={(e) => setQ(e.target.value)} /></label>
      </div>
      {items.length === 0 && <p className="muted">No optional services for this term yet. Create one under Fee items, choosing “Optional” as the type.</p>}
      {item && (
        <div className="stats">
          <StatCard label="Service" value={item.name} />
          <StatCard label="Charge per student" value={money(item.amount, me.currency)} />
          <StatCard label="Opted in" value={item.optedIn} />
        </div>
      )}
      {data && (
        <div className="table-wrap"><table className="data-table">
          <thead><tr><th>Student</th><th>Class</th><th>Opted in</th></tr></thead>
          <tbody>{rows.map((s) => (
            <tr key={s.studentId}><td>{s.name}</td><td>{s.className}</td>
              <td><button className={`seg-btn ${s.optedIn ? "on tone-ok" : "tone-muted"}`} onClick={() => toggle(s)}>
                <Icon name={s.optedIn ? "check2" : "plus"} size={14} /> {s.optedIn ? "Opted in" : "Not opted in"}</button></td></tr>
          ))}{rows.length === 0 && <tr><td colSpan={3} className="muted">No students match.</td></tr>}</tbody>
        </table></div>
      )}
    </div>
  );
}
