import { useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ErrorBox, Modal } from "../components/ui";
import { errorText } from "../format";

const fmtTime = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const size = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

/** WhatsApp-style chat inside the school: one-to-one and staff groups, files, and read receipts. Free for every package. */
export default function ChatPage({ me }) {
  const [convs, setConvs] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [picker, setPicker] = useState(null);     // "direct" | "group" | null
  const [people, setPeople] = useState([]);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef(null);
  const fileRef = useRef(null);
  const active = convs.find((c) => c.id === activeId);

  const loadConvs = () => apiClient.get("/chat/conversations").then((r) => setConvs(r.data)).catch(() => {});
  useEffect(() => { loadConvs(); const t = setInterval(loadConvs, 6000); return () => clearInterval(t); }, []);

  async function loadMsgs(id = activeId) {
    if (!id) return;
    try {
      const r = await apiClient.get(`/chat/conversations/${id}/messages`);
      setMsgs(r.data);
      await apiClient.post(`/chat/conversations/${id}/read`).catch(() => {});
    } catch (e) { setError(errorText(e)); }
  }
  useEffect(() => {
    if (!activeId) return undefined;
    loadMsgs(activeId);
    const t = setInterval(() => loadMsgs(activeId), 3000);
    return () => clearInterval(t);
  }, [activeId]); // eslint-disable-line
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs.length]);

  async function openPicker(kind) {
    setPicker(kind);
    const r = await apiClient.get("/chat/people").catch(() => ({ data: [] }));
    setPeople(r.data);
  }
  async function startDirect(p) {
    const r = await apiClient.post("/chat/conversations", { kind: "DIRECT", user_id: p.id });
    setPicker(null); await loadConvs(); setActiveId(r.data.id);
  }
  async function startGroup(title, ids) {
    try {
      const r = await apiClient.post("/chat/conversations", { kind: "GROUP", title, user_ids: ids });
      setPicker(null); await loadConvs(); setActiveId(r.data.id);
    } catch (e) { setError(errorText(e)); }
  }

  async function send(e) {
    e?.preventDefault();
    if (!activeId || (!text.trim() && !file)) return;
    setSending(true); setError("");
    try {
      const fd = new FormData();
      if (text.trim()) fd.append("body", text.trim());
      if (file) fd.append("file", file);
      await apiClient.post(`/chat/conversations/${activeId}/messages`, fd, { headers: { "Content-Type": undefined } });
      setText(""); setFile(null); if (fileRef.current) fileRef.current.value = "";
      await loadMsgs(activeId); loadConvs();
    } catch (err) { setError(errorText(err)); } finally { setSending(false); }
  }

  async function download(m) {
    const r = await apiClient.get(m.file.url, { responseType: "blob" });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement("a"); a.href = url; a.download = m.file.name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <div className="page chat-page">
      <ErrorBox message={error} />
      <div className="chat-shell">
        <aside className="chat-list">
          <div className="chat-list-head">
            <strong>Chats</strong>
            <div className="chat-list-actions">
              <button className="icon-pill" title="New chat" onClick={() => openPicker("direct")}><Icon name="plus" size={16} /></button>
              {me.role !== "PARENT" && <button className="icon-pill" title="New group" onClick={() => openPicker("group")}><Icon name="users" size={16} /></button>}
            </div>
          </div>
          {convs.length === 0 && <p className="muted pad">No chats yet. Start one with the + button.</p>}
          {convs.map((c) => (
            <button key={c.id} className={`chat-item ${c.id === activeId ? "on" : ""}`} onClick={() => setActiveId(c.id)}>
              <span className="avatar">{c.kind === "GROUP" ? "#" : c.title.charAt(0)}</span>
              <span className="chat-item-body">
                <span className="chat-item-title">{c.title}{c.kind === "GROUP" && <em className="muted small"> · group</em>}</span>
                <span className="chat-item-preview">{c.lastPreview || "No messages yet"}</span>
              </span>
              {c.unread > 0 && <span className="unread-badge">{c.unread}</span>}
            </button>
          ))}
        </aside>

        <section className="chat-thread">
          {!active && <div className="chat-empty"><Icon name="message" size={40} /><p>Choose a chat, or start a new one.</p></div>}
          {active && (
            <>
              <header className="chat-head">
                <div><strong>{active.title}</strong>
                  <div className="muted small">{active.kind === "GROUP" ? `${active.memberCount} members` : active.members[0]?.role?.toLowerCase()}</div></div>
                <button className="icon-pill" disabled title="Voice calls are coming in the next release"><Icon name="phone" size={16} /></button>
              </header>
              <div className="chat-body">
                {msgs.map((m) => (
                  <div key={m.id} className={`bubble-row ${m.mine ? "mine" : ""}`}>
                    <div className={`bubble ${m.mine ? "mine" : ""}`}>
                      {!m.mine && active.kind === "GROUP" && <div className="sender">{m.senderName}</div>}
                      {m.body && <div className="text">{m.body}</div>}
                      {m.file && (
                        <button className="file-chip" onClick={() => download(m)}>
                          <Icon name="download" size={16} /> <span>{m.file.name}</span> <span className="muted small">{size(m.file.size)}</span>
                        </button>
                      )}
                      <div className="meta">{fmtTime(m.createdAt)}{m.mine && <Ticks state={m.receipt} />}</div>
                    </div>
                  </div>
                ))}
                <div ref={endRef} />
              </div>
              <form className="composer" onSubmit={send}>
                <label className="icon-pill" title="Attach a file">
                  <Icon name="file" size={18} />
                  <input ref={fileRef} type="file" hidden onChange={(e) => setFile(e.target.files[0] || null)} />
                </label>
                <div className="composer-main">
                  {file && <div className="file-pending">{file.name} <button type="button" className="link" onClick={() => { setFile(null); if (fileRef.current) fileRef.current.value = ""; }}>remove</button></div>}
                  <textarea rows={1} placeholder="Type a message" value={text} onChange={(e) => setText(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
                </div>
                <button className="send-btn" disabled={sending || (!text.trim() && !file)}><Icon name="send" size={18} /></button>
              </form>
            </>
          )}
        </section>
      </div>

      {picker && (
        <PeoplePicker kind={picker} people={people} onClose={() => setPicker(null)} onDirect={startDirect} onGroup={startGroup} />
      )}
    </div>
  );
}

function Ticks({ state }) {
  if (!state) return null;
  const read = state === "READ";
  return <span className={`ticks ${read ? "read" : ""}`} title={read ? "Read" : state === "PARTIAL" ? "Read by some" : "Sent"}>{state === "SENT" ? "✓" : "✓✓"}</span>;
}

function PeoplePicker({ kind, people, onClose, onDirect, onGroup }) {
  const [title, setTitle] = useState("");
  const [chosen, setChosen] = useState([]);
  const toggle = (id) => setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  return (
    <Modal title={kind === "group" ? "New group chat" : "New chat"} onClose={onClose}>
      {kind === "group" && (
        <>
          <label className="field required"><span>Group name</span><input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <p className="muted small">Choose the staff to add. Groups are for staff only.</p>
        </>
      )}
      <div className="people">
        {people.map((p) => kind === "direct"
          ? <button key={p.id} className="person" onClick={() => onDirect(p)}><span className="avatar sm">{p.name.charAt(0)}</span>{p.name}<span className="muted small">{p.role.toLowerCase()}</span></button>
          : <label key={p.id} className="person"><input type="checkbox" checked={chosen.includes(p.id)} onChange={() => toggle(p.id)} /><span className="avatar sm">{p.name.charAt(0)}</span>{p.name}<span className="muted small">{p.role.toLowerCase()}</span></label>)}
        {people.length === 0 && <p className="muted">No one to chat with yet.</p>}
      </div>
      {kind === "group" && <div className="form-actions"><button className="primary" disabled={!title.trim() || chosen.length === 0} onClick={() => onGroup(title, chosen)}>Create group</button></div>}
    </Modal>
  );
}
