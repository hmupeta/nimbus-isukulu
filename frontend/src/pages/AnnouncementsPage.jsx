import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { Badge, ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText, fmtDate } from "../format";

/** Compose to the audiences you are allowed, and read what was sent to you. */
export default function AnnouncementsPage({ me }) {
  const [aud, setAud] = useState({ audiences: [], classes: [] });
  const [list, setList] = useState(null);
  const [f, setF] = useState({ title: "", body: "", audience: "", classId: "" });
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => apiClient.get("/announcements").then((r) => setList(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => {
    load();
    apiClient.get("/announcements/audiences").then((r) => { setAud(r.data); if (r.data.audiences[0]) setF((x) => ({ ...x, audience: r.data.audiences[0].id })); });
  }, []); // eslint-disable-line

  async function send(e) {
    e.preventDefault(); setError(""); setMsg("");
    try {
      const r = await apiClient.post("/announcements", { title: f.title, body: f.body, audience: f.audience, class_id: f.audience === "CLASS" ? f.classId : undefined });
      setMsg(`Sent to ${r.data.recipientCount} people.`); setF({ ...f, title: "", body: "" }); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function markRead(a) { await apiClient.post(`/announcements/${a.id}/read`).catch(() => {}); load(); }

  const canSend = aud.audiences.length > 0;
  return (
    <div className="page">
      <PageHeader title="Announcements" subtitle="Messages to the right people. Each one records exactly who it reached." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      {canSend && (
        <form className="card form spaced" onSubmit={send}>
          <h3><Icon name="message" size={18} /> New announcement</h3>
          <div className="filters">
            <label className="field" style={{ flex: 1 }}><span>To</span>
              <select value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })}>
                {aud.audiences.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}</select></label>
            {f.audience === "CLASS" && (
              <label className="field"><span>Class</span>
                <select value={f.classId} onChange={(e) => setF({ ...f, classId: e.target.value })} required>
                  <option value="">Choose…</option>{aud.classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            )}
          </div>
          <label className="field required"><span>Title</span><input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} required /></label>
          <label className="field required"><span>Message</span><textarea rows={4} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} required /></label>
          <div className="form-actions"><button className="primary"><Icon name="send" size={16} /> Send</button></div>
        </form>
      )}
      <div className="stack">
        {list?.map((a) => (
          <div key={a.id} className={`card spaced ann ${a.read ? "" : "unread"}`} onClick={() => !a.read && !a.mine && markRead(a)}>
            <div className="card-head">
              <div><strong>{a.title}</strong> {!a.read && !a.mine && <span className="new-dot">new</span>}</div>
              <span className="muted small">{fmtDate(a.createdAt?.slice(0, 10))}</span>
            </div>
            <p style={{ whiteSpace: "pre-wrap", margin: "6px 0" }}>{a.body}</p>
            <div className="muted small">From {a.authorName || "the school"} ({a.authorRole}) · {a.className ? `${a.className} · ` : ""}reached {a.recipientCount} people{a.mine ? " · sent by you" : ""}</div>
          </div>
        ))}
        {list?.length === 0 && <p className="muted">No announcements yet.</p>}
      </div>
    </div>
  );
}
