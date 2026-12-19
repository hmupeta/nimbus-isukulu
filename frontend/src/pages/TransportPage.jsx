import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate } from "../format";

const MANAGE = ["ADMIN", "HEADMASTER"];

/** Transport: the head teacher sets up vehicles, routes, stops, drivers and riders. Drivers run trips and record each child. */
export default function TransportPage({ me }) {
  const manage = MANAGE.includes(me.role);
  const [tab, setTab] = useState(manage ? "routes" : "trips");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  return (
    <div className="page">
      <PageHeader title="Transport" subtitle="Routes, stops and riders. A child rides once the transport fee is paid, and every pickup and drop-off is recorded." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="tabs">
        {manage && <button className={tab === "routes" ? "active" : ""} onClick={() => setTab("routes")}>Routes & riders</button>}
        {manage && <button className={tab === "fleet" ? "active" : ""} onClick={() => setTab("fleet")}>Vehicles & rules</button>}
        <button className={tab === "trips" ? "active" : ""} onClick={() => setTab("trips")}>Trips I run</button>
      </div>
      {tab === "routes" && manage && <Routes setError={setError} setMsg={setMsg} />}
      {tab === "fleet" && manage && <Fleet setError={setError} setMsg={setMsg} />}
      {tab === "trips" && <Trips me={me} setError={setError} setMsg={setMsg} />}
    </div>
  );
}

function Routes({ setError, setMsg }) {
  const [routes, setRoutes] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [people, setPeople] = useState([]);
  const [students, setStudents] = useState([]);
  const [enrol, setEnrol] = useState(null);
  const [newRoute, setNewRoute] = useState(null);
  const [gate, setGate] = useState(null);
  const [terms, setTerms] = useState([]);
  const load = () => apiClient.get("/transport/routes").then((r) => setRoutes(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => {
    load();
    apiClient.get("/transport/vehicles").then((r) => setVehicles(r.data));
    apiClient.get("/chat/people").then((r) => setPeople(r.data.filter((p) => p.role !== "PARENT")));
    apiClient.get("/students").then((r) => setStudents(r.data));
    apiClient.get("/terms").then((r) => setTerms(r.data));
  }, []); // eslint-disable-line
  const routeById = (id) => routes.find((r) => r.id === id);

  async function saveRoute(e) {
    e.preventDefault(); setError("");
    try {
      await apiClient.post("/transport/routes", { name: newRoute.name, vehicleId: newRoute.vehicleId || undefined, driverId: newRoute.driverId || undefined, stops: newRoute.stops.split("\n").map((s) => s.trim()).filter(Boolean) });
      setNewRoute(null); setMsg("Route created."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function checkGate(studentId, termId) {
    setGate(null);
    if (!studentId || !termId) return;
    const r = await apiClient.get("/transport/gate", { params: { student_id: studentId, term_id: termId } }).catch(() => null);
    if (r) setGate(r.data);
  }
  async function enrolNow(e) {
    e.preventDefault(); setError("");
    try {
      await apiClient.post("/transport/enrolments", { studentId: enrol.studentId, termId: enrol.termId, routeId: enrol.routeId, pickupId: enrol.pickupId, dropoffId: enrol.dropoffId });
      setEnrol(null); setGate(null); setMsg("Rider added to the route."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function endRider(id) {
    try { await apiClient.post(`/transport/enrolments/${id}/end`); setMsg("Rider removed from the route."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  const [riders, setRiders] = useState([]);
  useEffect(() => { apiClient.get("/transport/enrolments").then((r) => setRiders(r.data)).catch(() => {}); }, [routes]);

  return (
    <>
      <div className="filters">
        <ActionButton icon="plus" label="New route" tone="primary" onClick={() => setNewRoute({ name: "", vehicleId: "", driverId: "", stops: "" })} />
        <ActionButton icon="user" label="Add a rider" onClick={() => setEnrol({ studentId: "", termId: terms.find((t) => t.isCurrent)?.id || "", routeId: "", pickupId: "", dropoffId: "" })} />
      </div>
      <div className="card-grid">
        {routes.map((r) => (
          <div key={r.id} className="card route-card">
            <div className="card-head"><h3 style={{ margin: 0 }}><Icon name="map" size={18} /> {r.name}</h3><span className="chip chip-info">{r.riders} riders</span></div>
            <div className="muted small"><Icon name="truck" size={14} /> {r.vehicle || "No vehicle"} · Driver: {r.driver || "not assigned"}</div>
            <ol className="stop-list">{r.stops.map((s) => <li key={s.id}>{s.name}</li>)}</ol>
          </div>
        ))}
        {routes.length === 0 && <p className="muted">No routes yet. Create one to start.</p>}
      </div>
      <h2>Riders</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Student</th><th>Class</th><th>Route</th><th>Pick up</th><th>Drop off</th><th>Term</th><th /></tr></thead>
        <tbody>{riders.map((x) => (
          <tr key={x.id}><td>{x.student}</td><td>{x.className}</td><td>{x.route}</td><td>{x.pickup}</td><td>{x.dropoff}</td><td>{x.term}</td>
            <td className="actions-col"><IconAction icon="x" label="Remove rider" tone="danger" onClick={() => endRider(x.id)} /></td></tr>
        ))}{riders.length === 0 && <tr><td colSpan={7} className="muted">No riders yet.</td></tr>}</tbody>
      </table></div>

      {newRoute && (
        <Modal title="New route" onClose={() => setNewRoute(null)}>
          <form className="form" onSubmit={saveRoute}>
            <label className="field required"><span>Route name</span><input value={newRoute.name} onChange={(e) => setNewRoute({ ...newRoute, name: e.target.value })} required /></label>
            <label className="field"><span>Vehicle</span><select value={newRoute.vehicleId} onChange={(e) => setNewRoute({ ...newRoute, vehicleId: e.target.value })}><option value="">None yet</option>{vehicles.map((v) => <option key={v.id} value={v.id}>{v.registration}</option>)}</select></label>
            <label className="field"><span>Driver (a staff member)</span><select value={newRoute.driverId} onChange={(e) => setNewRoute({ ...newRoute, driverId: e.target.value })}><option value="">Not yet</option>{people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <label className="field required"><span>Stops in order (one per line)</span><textarea value={newRoute.stops} onChange={(e) => setNewRoute({ ...newRoute, stops: e.target.value })} required /></label>
            <div className="form-actions"><button type="button" onClick={() => setNewRoute(null)}>Cancel</button><button className="primary">Create route</button></div>
          </form>
        </Modal>
      )}

      {enrol && (
        <Modal title="Add a rider" onClose={() => { setEnrol(null); setGate(null); }}>
          <form className="form" onSubmit={enrolNow}>
            <label className="field required"><span>Student</span>
              <select value={enrol.studentId} onChange={(e) => { setEnrol({ ...enrol, studentId: e.target.value }); checkGate(e.target.value, enrol.termId); }} required>
                <option value="">Choose…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select></label>
            <label className="field required"><span>Term</span>
              <select value={enrol.termId} onChange={(e) => { setEnrol({ ...enrol, termId: e.target.value }); checkGate(enrol.studentId, e.target.value); }} required>
                {terms.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
            {gate && (gate.unlocked
              ? <InfoBox tone="success" message={`Transport is unlocked: ${gate.paid} paid of ${gate.transportFee} transport fee.`} />
              : <InfoBox tone="warn" message={gate.reason} />)}
            <label className="field required"><span>Route</span>
              <select value={enrol.routeId} onChange={(e) => setEnrol({ ...enrol, routeId: e.target.value, pickupId: "", dropoffId: "" })} required>
                <option value="">Choose…</option>{routes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
            {enrol.routeId && (
              <div className="filters">
                <label className="field required"><span>Pick-up stop</span>
                  <select value={enrol.pickupId} onChange={(e) => setEnrol({ ...enrol, pickupId: e.target.value })} required><option value="">Choose…</option>{routeById(enrol.routeId)?.stops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
                <label className="field required"><span>Drop-off stop</span>
                  <select value={enrol.dropoffId} onChange={(e) => setEnrol({ ...enrol, dropoffId: e.target.value })} required><option value="">Choose…</option>{routeById(enrol.routeId)?.stops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
              </div>
            )}
            <div className="form-actions"><button type="button" onClick={() => setEnrol(null)}>Cancel</button><button className="primary" disabled={gate && !gate.unlocked}>Add rider</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function Fleet({ setError, setMsg }) {
  const [vehicles, setVehicles] = useState([]);
  const [reg, setReg] = useState("");
  const [cap, setCap] = useState(30);
  const [pct, setPct] = useState(50);
  const load = () => apiClient.get("/transport/vehicles").then((r) => setVehicles(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/transport/settings").then((r) => setPct(r.data.unlockPercent)).catch(() => {}); }, []); // eslint-disable-line
  async function addVehicle(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/transport/vehicles", { registration: reg, capacity: cap }); setReg(""); setMsg("Vehicle added."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function saveRule() {
    setError("");
    try { await apiClient.put("/transport/settings", { unlockPercent: pct }); setMsg(`Transport unlocks once ${pct}% of the transport fee is paid.`); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="grid-2">
      <section className="card"><h3><Icon name="truck" size={18} /> Vehicles</h3>
        <form className="filters" onSubmit={addVehicle}>
          <input placeholder="Registration (e.g. ALP 1234)" value={reg} onChange={(e) => setReg(e.target.value)} required />
          <input type="number" min="1" value={cap} onChange={(e) => setCap(e.target.value)} title="Seats" />
          <ActionButton icon="plus" label="Add" tone="primary" />
        </form>
        <table className="data-table"><thead><tr><th>Registration</th><th className="num">Seats</th></tr></thead>
          <tbody>{vehicles.map((v) => <tr key={v.id}><td>{v.registration}</td><td className="num">{v.capacity}</td></tr>)}</tbody></table>
      </section>
      <section className="card"><h3><Icon name="shield" size={18} /> Unlock rule</h3>
        <p className="muted">A child may ride once this share of the transport fee is paid on the term invoice.</p>
        <label className="field"><span>Share of the transport fee that must be paid (%)</span><input type="number" min="0" max="100" value={pct} onChange={(e) => setPct(e.target.value)} /></label>
        <div className="form-actions" style={{ justifyContent: "flex-start" }}><ActionButton icon="check" label="Save rule" tone="primary" onClick={saveRule} /></div>
      </section>
    </div>
  );
}

function Trips({ me, setError, setMsg }) {
  const [routes, setRoutes] = useState([]);
  const [trips, setTrips] = useState([]);
  const [open, setOpen] = useState(null);
  const [session, setSession] = useState("MORNING");
  const mine = me.role === "HEADMASTER" || me.role === "ADMIN" ? routes : routes.filter((r) => r.driverId === me.id);
  const load = () => {
    apiClient.get("/transport/routes").then((r) => setRoutes(r.data)).catch((e) => setError(errorText(e)));
    apiClient.get("/transport/trips").then((r) => setTrips(r.data)).catch(() => {});
  };
  useEffect(() => { load(); }, []);  // eslint-disable-line

  async function start(route) {
    setError(""); setMsg("");
    try {
      const r = await apiClient.post("/transport/trips", { routeId: route.id, session });
      const m = await apiClient.get(`/transport/trips/${r.data.id}/manifest`);
      setOpen({ ...m.data, id: r.data.id }); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function openTrip(t) {
    const m = await apiClient.get(`/transport/trips/${t.id}/manifest`).catch((e) => { setError(errorText(e)); return null; });
    if (m) setOpen({ ...m.data, id: t.id, ended: !!t.endedAt });
  }
  async function record(studentId, kind) {
    setError("");
    try { await apiClient.post(`/transport/trips/${open.id}/events`, { studentId, kind }); openTrip({ id: open.id }); }
    catch (err) { setError(errorText(err)); }
  }
  async function end() {
    try { await apiClient.post(`/transport/trips/${open.id}/end`); setMsg("Trip ended. Parents can now see today's times."); setOpen(null); load(); }
    catch (err) { setError(errorText(err)); }
  }

  return (
    <>
      <div className="filters">
        <label className="field"><span>Session</span>
          <select value={session} onChange={(e) => setSession(e.target.value)}><option value="MORNING">Morning run</option><option value="AFTERNOON">Afternoon run</option></select></label>
      </div>
      <div className="card-grid">
        {mine.map((r) => (
          <div key={r.id} className="card route-card">
            <h3 style={{ margin: 0 }}><Icon name="truck" size={18} /> {r.name}</h3>
            <p className="muted small">{r.riders} riders · {r.stops.length} stops</p>
            <ActionButton icon="send" label="Start this run" tone="primary" onClick={() => start(r)} />
          </div>
        ))}
        {mine.length === 0 && <p className="muted">You are not driving any route yet. The head teacher assigns drivers to routes.</p>}
      </div>

      {open && (
        <section className="card spaced">
          <div className="card-head"><h3 style={{ margin: 0 }}>{open.route} · {open.session.toLowerCase()} · {fmtDate(open.date)}</h3>
            {!open.ended && <ActionButton icon="check" label="End trip" tone="primary" onClick={end} />}</div>
          <div className="roster">
            {open.riders.map((x) => {
              const last = x.events[x.events.length - 1];
              return (
                <div key={x.studentId} className="rider-card">
                  <div><strong>{x.name}</strong><div className="muted small">{x.pickup} → {x.dropoff}</div></div>
                  <div className="rider-actions">
                    <button className="seg-btn tone-ok" onClick={() => record(x.studentId, "BOARDED")} disabled={open.ended}><Icon name="check2" size={14} /> Boarded</button>
                    <button className="seg-btn tone-info" onClick={() => record(x.studentId, "DROPPED")} disabled={open.ended}><Icon name="map" size={14} /> Dropped</button>
                    <button className="seg-btn tone-bad" onClick={() => record(x.studentId, "ABSENT")} disabled={open.ended}><Icon name="x" size={14} /> Absent</button>
                  </div>
                  <div className="muted small">{last ? `${last.kind.toLowerCase()} at ${new Date(last.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}${last.stop ? ` · ${last.stop}` : ""}` : "Not recorded yet"}</div>
                </div>
              );
            })}
            {open.riders.length === 0 && <p className="muted">No riders on this route yet.</p>}
          </div>
        </section>
      )}

      <h2>Recent runs</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Date</th><th>Route</th><th>Run</th><th>Status</th><th /></tr></thead>
        <tbody>{trips.map((t) => (
          <tr key={t.id}><td>{fmtDate(t.date)}</td><td>{t.route}</td><td>{t.session.toLowerCase()}</td>
            <td><span className={`chip ${t.endedAt ? "chip-muted" : "chip-ok"}`}>{t.endedAt ? "ended" : "running"}</span></td>
            <td className="actions-col"><ActionButton icon="eye" label="Open" onClick={() => openTrip(t)} /></td></tr>
        ))}{trips.length === 0 && <tr><td colSpan={5} className="muted">No runs yet.</td></tr>}</tbody>
      </table></div>
    </>
  );
}
