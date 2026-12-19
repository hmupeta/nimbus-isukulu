import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate } from "../format";

const MANAGE = ["ADMIN", "HEADMASTER"];
const TYPES = [["JUNIOR_SCHOOL", "Junior school"], ["SCHOOL", "School (secondary)"], ["COLLEGE", "College"], ["UNIVERSITY", "University"]];
const ROLL = [["IN", "In", "ok"], ["OUT", "Out on exeat", "info"], ["INFIRMARY", "Infirmary", "warn"], ["ABSENT", "Absent", "bad"]];

/** Boarding: residences and beds, allocations, the night roll call, exeats (junior schools), and the school type. */
export default function AccommodationPage({ me }) {
  const manage = MANAGE.includes(me.role);
  const [tab, setTab] = useState("residences");
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { apiClient.get("/school/profile").then((r) => setProfile(r.data)).catch(() => {}); }, []);
  const tabs = [["residences", "Residences & beds"], ["allocations", "Allocations"], ["roll", "Night roll call"]];
  if (profile?.exeatsEnabled) tabs.push(["exeats", "Exeats"]);
  if (manage) tabs.push(["school", "School type"]);
  return (
    <div className="page">
      <PageHeader title="Boarding" subtitle="Residences, beds, the night roll call and exeats. Each residence takes one gender only." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="tabs">{tabs.map(([k, l]) => <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === "residences" && <Residences manage={manage} setError={setError} setMsg={setMsg} />}
      {tab === "allocations" && <Allocations manage={manage} setError={setError} setMsg={setMsg} />}
      {tab === "roll" && <RollCall setError={setError} setMsg={setMsg} />}
      {tab === "exeats" && profile?.exeatsEnabled && <Exeats manage={manage} setError={setError} setMsg={setMsg} />}
      {tab === "school" && manage && <SchoolType profile={profile} setProfile={setProfile} setError={setError} setMsg={setMsg} />}
    </div>
  );
}

function Residences({ manage, setError, setMsg }) {
  const [list, setList] = useState([]);
  const [people, setPeople] = useState([]);
  const [form, setForm] = useState(null);
  const [room, setRoom] = useState(null);
  const load = () => apiClient.get("/accommodation/residences").then((r) => setList(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/chat/people").then((r) => setPeople(r.data.filter((p) => p.role !== "PARENT"))); }, []); // eslint-disable-line

  async function create(e) {
    e.preventDefault(); setError("");
    try {
      const r = await apiClient.post("/accommodation/residences", { name: form.name, gender: form.gender, wardenId: form.wardenId || undefined });
      await apiClient.patch(`/accommodation/residences/${r.data.id}`, { feePerPeriod: Number(form.fee || 0) });
      setForm(null); setMsg("Residence added."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function saveRoom(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/accommodation/rooms", { residenceId: room.residenceId, name: room.name, bedsCount: Number(room.beds) }); setRoom(null); setMsg("Room added."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function toggleBed(b) {
    try { await apiClient.post(`/accommodation/beds/${b.id}/status`, { status: b.status === "AVAILABLE" ? "OUT_OF_SERVICE" : "AVAILABLE" }); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      {manage && <div className="filters"><ActionButton icon="plus" label="New residence" tone="primary" onClick={() => setForm({ name: "", gender: "FEMALE", wardenId: "", fee: "" })} /></div>}
      <div className="card-grid">
        {list.map((r) => (
          <div key={r.id} className="card residence-card">
            <div className="card-head"><h3 style={{ margin: 0 }}><Icon name="shield" size={18} /> {r.name}</h3>
              <span className={`chip ${r.gender === "FEMALE" ? "chip-warn" : "chip-info"}`}>{r.gender === "FEMALE" ? "Girls" : "Boys"}</span></div>
            <div className="muted small">Warden: {r.warden || "not set"} · Fee per term: {r.feePerPeriod ? `ZMW ${r.feePerPeriod.toFixed(2)}` : "none"}</div>
            <div className="stats-inline">
              <span><b>{r.occupancy.occupied}</b> occupied</span><span><b>{r.occupancy.free}</b> free</span><span><b>{r.occupancy.beds}</b> beds</span>
            </div>
            {r.rooms.map((x) => (
              <div key={x.id} className="room-row"><span className="room-name">{x.name}</span>
                <div className="bed-chips">{x.beds.map((b) => (
                  <button key={b.id} className={`bed ${b.status === "AVAILABLE" ? "free" : "oos"}`} title={manage ? "Click to take out of service or back in" : b.label}
                    onClick={() => manage && toggleBed(b)} disabled={!manage}>{b.label}</button>))}</div></div>
            ))}
            {manage && <ActionButton icon="plus" label="Add room" onClick={() => setRoom({ residenceId: r.id, name: "", beds: 2 })} />}
          </div>
        ))}
        {list.length === 0 && <p className="muted">No residences yet.</p>}
      </div>

      {form && (
        <Modal title="New residence" onClose={() => setForm(null)}>
          <form className="form" onSubmit={create}>
            <label className="field required"><span>Name</span><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></label>
            <label className="field required"><span>For</span>
              <select value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}><option value="FEMALE">Girls only</option><option value="MALE">Boys only</option></select></label>
            <label className="field"><span>Warden</span>
              <select value={form.wardenId} onChange={(e) => setForm({ ...form, wardenId: e.target.value })}><option value="">Not yet</option>{people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <label className="field"><span>Fee per term (ZMW, 0 for none)</span><input type="number" min="0" step="0.01" value={form.fee} onChange={(e) => setForm({ ...form, fee: e.target.value })} /></label>
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Save</button></div>
          </form>
        </Modal>
      )}
      {room && (
        <Modal title="Add a room" onClose={() => setRoom(null)}>
          <form className="form" onSubmit={saveRoom}>
            <label className="field required"><span>Room name or number</span><input value={room.name} onChange={(e) => setRoom({ ...room, name: e.target.value })} required /></label>
            <label className="field required"><span>Number of beds</span><input type="number" min="1" max="20" value={room.beds} onChange={(e) => setRoom({ ...room, beds: e.target.value })} required /></label>
            <div className="form-actions"><button type="button" onClick={() => setRoom(null)}>Cancel</button><button className="primary">Add room</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function Allocations({ manage, setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [residences, setResidences] = useState([]);
  const [students, setStudents] = useState([]);
  const [terms, setTerms] = useState([]);
  const [form, setForm] = useState(null);
  const load = () => apiClient.get("/accommodation/allocations").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => {
    load();
    apiClient.get("/accommodation/residences").then((r) => setResidences(r.data));
    apiClient.get("/students").then((r) => setStudents(r.data));
    apiClient.get("/terms").then((r) => setTerms(r.data));
  }, []); // eslint-disable-line
  const chosen = residences.find((r) => r.id === form?.residenceId);
  const freeBeds = chosen ? chosen.rooms.flatMap((x) => x.beds.filter((b) => b.status === "AVAILABLE").map((b) => ({ ...b, room: x.name }))) : [];
  const eligible = chosen ? students.filter((s) => s.gender === (chosen.gender === "FEMALE" ? "Female" : "Male")) : [];

  async function allocate(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/accommodation/allocations", { studentId: form.studentId, bedId: form.bedId, termId: form.termId }); setForm(null); setMsg("Bed allocated. The bed fee joins the term invoice."); load(); apiClient.get("/accommodation/residences").then((r) => setResidences(r.data)); }
    catch (err) { setError(errorText(err)); }
  }
  async function end(a) {
    try { await apiClient.post(`/accommodation/allocations/${a.id}/end`); setMsg("Bed released."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      {manage && <div className="filters"><ActionButton icon="plus" label="Allocate a bed" tone="primary" onClick={() => setForm({ residenceId: "", studentId: "", bedId: "", termId: terms.find((t) => t.isCurrent)?.id || "" })} /></div>}
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Student</th><th>Gender</th><th>Residence</th><th>Room</th><th>Bed</th><th>Term</th><th>Since</th><th /></tr></thead>
        <tbody>{rows.map((a) => (
          <tr key={a.id}><td>{a.student}</td><td>{a.gender}</td><td>{a.residence}</td><td>{a.room}</td><td>{a.bed}</td><td>{a.term}</td><td>{fmtDate(a.startDate)}</td>
            <td className="actions-col">{manage && <IconAction icon="x" label="Release bed" tone="danger" onClick={() => end(a)} />}</td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={8} className="muted">No boarders yet.</td></tr>}</tbody>
      </table></div>
      {form && (
        <Modal title="Allocate a bed" onClose={() => setForm(null)}>
          <form className="form" onSubmit={allocate}>
            <label className="field required"><span>Residence</span>
              <select value={form.residenceId} onChange={(e) => setForm({ ...form, residenceId: e.target.value, bedId: "", studentId: "" })} required>
                <option value="">Choose…</option>{residences.map((r) => <option key={r.id} value={r.id}>{r.name} ({r.gender === "FEMALE" ? "girls" : "boys"})</option>)}</select></label>
            <label className="field required"><span>Student</span>
              <select value={form.studentId} onChange={(e) => setForm({ ...form, studentId: e.target.value })} required>
                <option value="">Choose…</option>{eligible.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select>
              {chosen && eligible.length === 0 && <small className="muted">No students of this gender are recorded yet.</small>}</label>
            <label className="field required"><span>Free bed</span>
              <select value={form.bedId} onChange={(e) => setForm({ ...form, bedId: e.target.value })} required>
                <option value="">Choose…</option>{freeBeds.map((b) => <option key={b.id} value={b.id}>{b.room} · {b.label}</option>)}</select></label>
            <label className="field required"><span>Term</span>
              <select value={form.termId} onChange={(e) => setForm({ ...form, termId: e.target.value })} required>{terms.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Allocate</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function RollCall({ setError, setMsg }) {
  const [residences, setResidences] = useState([]);
  const [resId, setResId] = useState("");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [roll, setRoll] = useState(null);
  useEffect(() => { apiClient.get("/accommodation/residences").then((r) => { setResidences(r.data); if (r.data[0]) setResId(r.data[0].id); }).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  useEffect(() => {
    if (!resId) return;
    apiClient.get("/accommodation/roll", { params: { residence_id: resId, date } }).then((r) => setRoll(r.data)).catch((e) => { setRoll(null); setError(errorText(e)); });
  }, [resId, date]); // eslint-disable-line

  const setRow = (sid, k, v) => setRoll({ ...roll, rows: roll.rows.map((x) => (x.studentId === sid ? { ...x, [k]: v } : x)) });
  async function save() {
    setError(""); setMsg("");
    try {
      const r = await apiClient.post("/accommodation/roll", { residenceId: resId, date, marks: roll.rows.filter((x) => x.status).map((x) => ({ studentId: x.studentId, status: x.status, note: x.note || "" })) });
      setRoll(r.data); setMsg("Night roll call saved. Changes after this are kept on record.");
    } catch (err) { setError(errorText(err)); }
  }
  const counts = (roll?.rows || []).reduce((a, x) => { if (x.status) a[x.status] = (a[x.status] || 0) + 1; return a; }, {});
  return (
    <>
      <div className="filters">
        <label className="field"><span>Residence</span><select value={resId} onChange={(e) => setResId(e.target.value)}>{residences.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
        <label className="field"><span>Night of</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
      </div>
      {roll && (
        <>
          <div className="stats">{ROLL.map(([k, l, t]) => <div key={k} className={`stat-pill tone-${t}`}>{l} <b>{counts[k] || 0}</b></div>)}</div>
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Boarder</th><th>Bed</th><th>Mark</th><th>Note</th></tr></thead>
            <tbody>{roll.rows.map((x) => (
              <tr key={x.studentId}><td>{x.name}{x.exeat && <div className="muted small">Exeat: {x.exeat.status.toLowerCase()} · {x.exeat.reason}</div>}</td><td>{x.room} · {x.bed}</td>
                <td><div className="seg">{ROLL.map(([k, l, t]) => (
                  <button key={k} type="button" className={`seg-btn tone-${t} ${x.status === k ? "on" : ""}`} onClick={() => setRow(x.studentId, "status", k)}>{l}</button>))}</div></td>
                <td><input value={x.note || ""} onChange={(e) => setRow(x.studentId, "note", e.target.value)} /></td></tr>
            ))}{roll.rows.length === 0 && <tr><td colSpan={4} className="muted">No boarders in this residence.</td></tr>}</tbody>
          </table></div>
          <div className="form-actions"><ActionButton icon="check" label="Save roll call" tone="primary" onClick={save} /></div>
        </>
      )}
    </>
  );
}

function Exeats({ manage, setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [students, setStudents] = useState([]);
  const [form, setForm] = useState(null);
  const load = () => apiClient.get("/accommodation/exeats").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/students").then((r) => setStudents(r.data)); }, []); // eslint-disable-line
  async function request(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/accommodation/exeats", { studentId: form.studentId, outDate: form.out, returnDate: form.back, reason: form.reason }); setForm(null); setMsg("Exeat requested. The warden approves it."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function act(ex, action) {
    setError("");
    try { await apiClient.post(`/accommodation/exeats/${ex.id}/${action}`); setMsg(`Exeat ${action.replace("_", " ")}.`); load(); }
    catch (err) { setError(errorText(err)); }
  }
  const NEXT = { REQUESTED: [["approve", "Approve", "check", "primary"], ["reject", "Reject", "x", "danger"]], APPROVED: [["sign_out", "Sign out", "send", ""]], OUT: [["return", "Signed back in", "check", "primary"]] };
  return (
    <>
      <div className="filters"><ActionButton icon="plus" label="Request exeat" tone="primary" onClick={() => setForm({ studentId: "", out: "", back: "", reason: "" })} /></div>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Boarder</th><th>Leaves</th><th>Returns</th><th>Reason</th><th>Status</th><th /></tr></thead>
        <tbody>{rows.map((x) => (
          <tr key={x.id}><td>{x.student}<div className="muted small">{x.residence}</div></td><td>{fmtDate(x.outDate)}</td><td>{fmtDate(x.returnDate)}</td><td className="muted">{x.reason || "—"}</td>
            <td><span className={`chip ${x.status === "OUT" ? "chip-info" : x.status === "APPROVED" ? "chip-ok" : x.status === "REQUESTED" ? "chip-warn" : "chip-muted"}`}>{x.status.toLowerCase()}</span>{x.returnedLate && <div className="text-red small">returned late</div>}</td>
            <td className="actions-col">{manage && (NEXT[x.status] || []).map(([a, l, icon, tone]) => <ActionButton key={a} icon={icon} label={l} tone={tone === "primary" ? "primary" : tone === "danger" ? "danger" : "default"} onClick={() => act(x, a)} />)}
              {manage && ["REQUESTED", "APPROVED"].includes(x.status) && <IconAction icon="ban" label="Cancel" tone="danger" onClick={() => act(x, "cancel")} />}</td></tr>
        ))}{rows.length === 0 && <tr><td colSpan={6} className="muted">No exeats yet.</td></tr>}</tbody>
      </table></div>
      {form && (
        <Modal title="Request an exeat" onClose={() => setForm(null)}>
          <form className="form" onSubmit={request}>
            <label className="field required"><span>Boarder</span>
              <select value={form.studentId} onChange={(e) => setForm({ ...form, studentId: e.target.value })} required><option value="">Choose…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select></label>
            <div className="filters">
              <label className="field required"><span>Leaves on</span><input type="date" value={form.out} onChange={(e) => setForm({ ...form, out: e.target.value })} required /></label>
              <label className="field required"><span>Returns on</span><input type="date" value={form.back} onChange={(e) => setForm({ ...form, back: e.target.value })} required /></label>
            </div>
            <label className="field"><span>Reason</span><input value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></label>
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Send for approval</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function SchoolType({ profile, setProfile, setError, setMsg }) {
  const [t, setT] = useState(profile?.schoolType || "SCHOOL");
  async function save() {
    setError("");
    try { const r = await apiClient.put("/school/profile", { schoolType: t }); setProfile(r.data); setMsg(`Saved. Billing is per ${r.data.billingPeriodLabel}.`); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="card form">
      <h3><Icon name="settings" size={18} /> What kind of institution is this?</h3>
      <p className="muted">This sets how bed fees are billed (per term or per semester) and whether exeats are used.</p>
      {TYPES.map(([k, l]) => (
        <label key={k} className="field check"><input type="radio" name="stype" checked={t === k} onChange={() => setT(k)} /><span>{l}</span></label>
      ))}
      <div className="form-actions"><button className="primary" onClick={save}><Icon name="check" size={16} /> Save school type</button></div>
    </div>
  );
}
