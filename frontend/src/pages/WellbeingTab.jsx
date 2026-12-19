import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { Donut, LineChart } from "../components/Charts";
import { ErrorBox, StatCard } from "../components/ui";
import { errorText, fmtDate } from "../format";

/** The books the child has out, due dates, and any library fine. */
function LibraryCard({ childId }) {
  const [v, setV] = useState(null);
  useEffect(() => { apiClient.get(`/parent/children/${childId}/library`).then((r) => setV(r.data)).catch(() => {}); }, [childId]);
  if (!v) return null;
  return (
    <section className="card spaced"><h3><Icon name="book" size={18} /> Library</h3>
      {v.out.length === 0 && <p className="muted">No books out.</p>}
      {v.out.map((l) => <div key={l.id} className="xrow"><span>{l.book}</span><span className={l.overdue ? "text-red" : "muted"}>due {fmtDate(l.dueOn)}{l.overdue ? " · overdue" : ""}</span></div>)}
      {v.fines > 0 && <p className="text-red"><strong>Library fines: ZMW {v.fines.toFixed(2)}</strong></p>}
    </section>
  );
}

/** What the child is learning, and how far they have got. */
function LearningCard({ childId }) {
  const [v, setV] = useState(null);
  useEffect(() => { apiClient.get(`/parent/children/${childId}/learning`).then((r) => setV(r.data)).catch(() => {}); }, [childId]);
  if (!v || v.length === 0) return null;
  return (
    <section className="card spaced"><h3><Icon name="grad" size={18} /> Learning</h3>
      {v.map((c, i) => <div key={i} className="xrow"><span>{c.course} <span className="muted small">({c.subject})</span></span><span className="muted">{c.lessonsDone} of {c.lessonsTotal} lessons{c.quizAverage != null ? ` · quizzes ${c.quizAverage}%` : ""} · {c.status}</span></div>)}
    </section>
  );
}

/** Sick bay: whether the child is in it, and the dates of each visit. No clinical notes. */
function InfirmaryCard({ childId }) {
  const [v, setV] = useState(null);
  useEffect(() => { apiClient.get(`/parent/children/${childId}/infirmary`).then((r) => setV(r.data)).catch(() => {}); }, [childId]);
  if (!v) return null;
  return (
    <section className="card spaced accom-card"><h3><Icon name="alert" size={18} /> Sick bay</h3>
      <p>{v.inBay ? <strong className="text-red">Currently in the sick bay.</strong> : "Not in the sick bay."}</p>
      {v.visits.map((x, i) => <div key={i} className="xrow"><span>Admitted {fmtDate(x.admittedOn)}</span><span className="muted">{x.dischargedOn ? `discharged ${fmtDate(x.dischargedOn)}` : "still there"}</span></div>)}
      <p className="muted small">Clinical details are kept by the school nurse and boarding warden.</p>
    </section>
  );
}

/** The child's bed, and (junior schools only) the exits they make. */
function AccommodationCard({ childId }) {
  const [a, setA] = useState(null);
  const [ex, setEx] = useState(null);
  useEffect(() => {
    apiClient.get(`/parent/children/${childId}/accommodation`).then((r) => setA(r.data)).catch(() => {});
    apiClient.get(`/parent/children/${childId}/exeats`).then((r) => setEx(r.data)).catch(() => {});
  }, [childId]);
  if (!a) return null;
  return (
    <section className="card spaced accom-card"><h3><Icon name="shield" size={18} /> Boarding</h3>
      {!a.boarder && <p className="muted">Not boarding this term.</p>}
      {a.boarder && <p><strong>{a.residence}</strong> · room {a.room}, bed {a.bed} · {a.term}</p>}
      {ex?.enabled && (
        <>
          <h4>Exits this term</h4>
          {ex.exeats.length === 0 && <p className="muted small">No exits recorded.</p>}
          {ex.exeats.map((e) => (
            <div key={e.id} className="xrow"><span>{fmtDate(e.outDate)} → {fmtDate(e.returnDate)} · {e.reason || "exeat"}</span>
              <span className="muted">{e.status.toLowerCase()}{e.signedOutAt ? ` · left ${new Date(e.signedOutAt).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}` : ""}{e.returnedAt ? ` · back ${new Date(e.returnedAt).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}` : ""}</span></div>
          ))}
        </>
      )}
    </section>
  );
}

/** The child's transport: route, stops, driver, and each trip's boarding and drop-off times. */
function TransportCard({ childId }) {
  const [t, setT] = useState(null);
  useEffect(() => { apiClient.get(`/parent/children/${childId}/transport`).then((r) => setT(r.data)).catch(() => {}); }, [childId]);
  if (!t) return null;
  return (
    <section className="card spaced transport-card"><h3><Icon name="truck" size={18} /> School transport</h3>
      {!t.enrolled && <p className="muted">Not on a school bus route this term. Transport opens once the transport fee share is paid.</p>}
      {t.enrolled && <p><strong>{t.route}</strong> · pick up at {t.pickup}, drop off at {t.dropoff}{t.driver ? ` · driver ${t.driver}` : ""}</p>}
      {t.trips.map((tr, i) => (
        <div key={i} className="trip-row"><strong className="small">{fmtDate(tr.date)} · {tr.session.toLowerCase()}</strong>
          {tr.events.length === 0 && <div className="muted small">No record for this child on this run.</div>}
          {tr.events.map((e, j) => <div key={j} className="ev"><span>{e.kind.toLowerCase()}{e.stop ? ` at ${e.stop}` : ""}</span><span className="muted">{new Date(e.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span></div>)}
        </div>
      ))}
    </section>
  );
}

/** A parent's view of one child: attendance trend and counts, and every offence on record, straight away. */
export default function WellbeingTab({ childId }) {
  const [att, setAtt] = useState(null);
  const [off, setOff] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    apiClient.get(`/parent/children/${childId}/attendance`).then((r) => setAtt(r.data)).catch((e) => setError(errorText(e)));
    apiClient.get(`/parent/children/${childId}/offences`).then((r) => setOff(r.data)).catch((e) => setError(errorText(e)));
  }, [childId]);
  if (!att || !off) return <ErrorBox message={error} />;
  const pct = (v) => (v == null ? "—" : `${v}%`);
  return (
    <div className="wellbeing">
      <ErrorBox message={error} />
      <div className="stats">
        <StatCard label="Attendance at register" value={pct(att.registerRate)} />
        <StatCard label="Attendance in lessons" value={pct(att.periodRate)} />
        <StatCard label="Lates" value={att.counts.LATE} />
        <StatCard label="Absences" value={att.counts.ABSENT} />
        <StatCard label="Offences on record" value={off.active} />
      </div>
      <div className="grid-2">
        <section className="card chart-card"><h3><Icon name="check" size={18} /> Weekly attendance trend</h3>
          <LineChart data={att.weekly.map((w) => ({ label: w.weekStart, value: w.presentPct }))} xKey="label" yKey="value" /></section>
        <section className="card chart-card"><h3><Icon name="check" size={18} /> Attendance mix</h3>
          <Donut parts={["PRESENT", "LATE", "ABSENT", "EXCUSED"].map((k) => ({ label: k.charAt(0) + k.slice(1).toLowerCase(), value: att.counts[k] || 0 }))} /></section>
      </div>
      <LibraryCard childId={childId} />
      <LearningCard childId={childId} />
      <AccommodationCard childId={childId} />
      <InfirmaryCard childId={childId} />
      <TransportCard childId={childId} />
      <section className="card spaced"><h3><Icon name="alert" size={18} /> Conduct record for {off.name}</h3>
        {off.offences.length === 0 && <p className="muted">No offences recorded. Keep it up.</p>}
        {off.offences.map((o) => (
          <div key={o.id} className={`offence-row sev-${o.severity.toLowerCase()} ${o.voided ? "void" : ""}`}>
            <div><strong>{o.offenceType}</strong> <span className="muted small">· {fmtDate(o.occurredOn)} · {o.className}</span>
              {o.voided && <span className="muted small"> (voided)</span>}</div>
            {o.description && <div className="small">{o.description}</div>}
            {o.actionTaken && <div className="muted small">Action taken: {o.actionTaken}</div>}
          </div>
        ))}
      </section>
      <section className="card spaced"><h3>Recent lessons and register</h3>
        <div className="table-wrap"><table className="data-table">
          <thead><tr><th>Date</th><th>Where</th><th>Status</th></tr></thead>
          <tbody>{att.recent.map((m, i) => <tr key={i}><td>{fmtDate(m.date)}</td><td>{m.subject}</td><td><span className={`tag-status s-${m.status.toLowerCase()}`}>{m.status.toLowerCase()}</span></td></tr>)}</tbody>
        </table></div>
      </section>
    </div>
  );
}
