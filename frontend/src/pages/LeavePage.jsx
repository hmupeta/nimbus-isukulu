import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { Modal, ErrorBox, InfoBox, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate } from "../format";

const CHIP = { PENDING: "chip-warn", APPROVED: "chip-ok", REJECTED: "chip-bad", CANCELLED: "chip-muted" };

/** Leave for every staff member: balances, requests, and (for head teacher and admin) approvals and leave types. */
export default function LeavePage({ me }) {
  const decider = ["ADMIN", "HEADMASTER"].includes(me.role);
  const [balance, setBalance] = useState(null);
  const [types, setTypes] = useState([]);
  const [mine, setMine] = useState([]);
  const [all, setAll] = useState([]);
  const [form, setForm] = useState(null);
  const [typeForm, setTypeForm] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => {
    apiClient.get("/leave/balance").then((r) => setBalance(r.data)).catch((e) => setError(errorText(e)));
    apiClient.get("/leave/types").then((r) => setTypes(r.data)).catch(() => {});
    apiClient.get("/leave/requests").then((r) => setAll(r.data)).catch(() => {});
  };
  useEffect(() => { load(); }, []);
  useEffect(() => { setMine(all.filter((r) => r.staffId === me.id)); }, [all, me.id]);

  async function submit(e) {
    e.preventDefault(); setError(""); setMsg("");
    try {
      await apiClient.post("/leave/requests", { leaveTypeId: form.typeId, startDate: form.start, endDate: form.end, reason: form.reason, documentNote: form.doc });
      setForm(null); setMsg("Leave request sent to the head teacher."); load();
    } catch (err) { setError(errorText(err)); }
  }
  async function decide(r, action) {
    setError(""); setMsg("");
    try { await apiClient.post(`/leave/requests/${r.id}/decide`, { action, note: action === "REJECT" ? "Not approved" : "" }); setMsg(`${action === "APPROVE" ? "Approved" : "Rejected"}.`); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function cancel(r) {
    setError(""); setMsg("");
    try { await apiClient.post(`/leave/requests/${r.id}/cancel`); setMsg("Leave cancelled."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function saveType(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/leave/types", typeForm); setTypeForm(null); setMsg("Leave type saved."); load(); }
    catch (err) { setError(errorText(err)); }
  }

  const pending = all.filter((r) => r.status === "PENDING" && r.staffId !== me.id);
  return (
    <div className="page">
      <PageHeader title="Leave" subtitle="Request leave, see what is left, and track your requests.">
        <ActionButton icon="plus" label="Request leave" tone="primary" onClick={() => setForm({ typeId: types.find((t) => t.active)?.id || "", start: "", end: "", reason: "", doc: "" })} />
      </PageHeader>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />

      <div className="stats">
        {(balance?.balances || []).map((b) => (
          <StatCard key={b.leaveType} label={`${b.leaveType} (${balance.year})`} value={b.allowance == null ? `${b.used} used` : `${b.remaining} of ${b.allowance} left`} />
        ))}
      </div>

      <h2>My requests</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Type</th><th>From</th><th>To</th><th className="num">Days</th><th>Status</th><th /></tr></thead>
        <tbody>
          {mine.map((r) => (
            <tr key={r.id}>
              <td>{r.leaveType}{r.documentNote && <div className="muted small">Note: {r.documentNote}</div>}</td>
              <td>{fmtDate(r.startDate)}</td><td>{fmtDate(r.endDate)}</td><td className="num">{r.days}</td>
              <td><span className={`chip ${CHIP[r.status]}`}>{r.status.toLowerCase()}</span>{r.decisionNote && <div className="muted small">{r.decisionNote}</div>}</td>
              <td className="actions-col">{["PENDING", "APPROVED"].includes(r.status) && <IconAction icon="ban" label="Cancel leave" tone="danger" onClick={() => cancel(r)} />}</td>
            </tr>
          ))}
          {mine.length === 0 && <tr><td colSpan={6} className="muted">You have no leave requests yet.</td></tr>}
        </tbody>
      </table></div>

      {decider && (
        <>
          <h2>Waiting for your decision</h2>
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Staff</th><th>Type</th><th>Dates</th><th className="num">Days</th><th>Reason</th><th /></tr></thead>
            <tbody>
              {pending.map((r) => (
                <tr key={r.id}><td>{r.staffName}</td><td>{r.leaveType}{r.documentNote && <div className="muted small">Note: {r.documentNote}</div>}</td>
                  <td>{fmtDate(r.startDate)} – {fmtDate(r.endDate)}</td><td className="num">{r.days}</td><td className="muted">{r.reason || "—"}</td>
                  <td className="actions-col"><ActionButton icon="check" label="Approve" tone="primary" onClick={() => decide(r, "APPROVE")} /><ActionButton icon="x" label="Reject" tone="danger" onClick={() => decide(r, "REJECT")} /></td></tr>
              ))}
              {pending.length === 0 && <tr><td colSpan={6} className="muted">Nothing waiting for you.</td></tr>}
            </tbody>
          </table></div>

          <div className="card-head" style={{ marginTop: 24 }}><h2 style={{ margin: 0 }}>Leave types</h2>
            {me.role === "ADMIN" && <ActionButton icon="plus" label="New leave type" onClick={() => setTypeForm({ name: "", daysPerYear: "", paid: true, needsDocument: false, active: true })} />}</div>
          <p className="muted small">Set how many days each type allows per year, whether it is paid, and whether a note is needed. Changes apply to new requests.</p>
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Type</th><th className="num">Days per year</th><th>Paid</th><th>Note needed</th><th>Active</th><th /></tr></thead>
            <tbody>{types.map((t) => (
              <tr key={t.id}><td>{t.name}</td><td className="num">{t.daysPerYear ?? "No limit"}</td><td>{t.paid ? "Yes" : "No"}</td><td>{t.needsDocument ? "Yes" : "No"}</td><td>{t.active ? "Yes" : "No"}</td>
                <td className="actions-col">{me.role === "ADMIN" && <IconAction icon="edit" label="Edit" onClick={() => setTypeForm({ ...t, daysPerYear: t.daysPerYear ?? "" })} />}</td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}

      {form && (
        <Modal title="Request leave" onClose={() => setForm(null)}>
          <form className="form" onSubmit={submit}>
            <label className="field required"><span>Type</span>
              <select value={form.typeId} onChange={(e) => setForm({ ...form, typeId: e.target.value })} required>
                {types.filter((t) => t.active).map((t) => <option key={t.id} value={t.id}>{t.name}{t.daysPerYear ? ` · ${t.daysPerYear} days a year` : ""}</option>)}</select></label>
            <div className="filters">
              <label className="field required"><span>From</span><input type="date" value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} required /></label>
              <label className="field required"><span>To</span><input type="date" value={form.end} onChange={(e) => setForm({ ...form, end: e.target.value })} required /></label>
            </div>
            <label className="field"><span>Reason</span><input value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></label>
            {types.find((t) => t.id === form.typeId)?.needsDocument && (
              <label className="field required"><span>Medical note or reference (needed for longer absences)</span><input value={form.doc} onChange={(e) => setForm({ ...form, doc: e.target.value })} /></label>
            )}
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary"><Icon name="send" size={16} /> Send request</button></div>
          </form>
        </Modal>
      )}

      {typeForm && (
        <Modal title={typeForm.id ? "Edit leave type" : "New leave type"} onClose={() => setTypeForm(null)}>
          <form className="form" onSubmit={saveType}>
            <label className="field required"><span>Name</span><input value={typeForm.name} onChange={(e) => setTypeForm({ ...typeForm, name: e.target.value })} required /></label>
            <label className="field"><span>Days per year (blank for no limit)</span><input type="number" min="0" value={typeForm.daysPerYear} onChange={(e) => setTypeForm({ ...typeForm, daysPerYear: e.target.value })} /></label>
            <label className="field check"><input type="checkbox" checked={!!typeForm.paid} onChange={(e) => setTypeForm({ ...typeForm, paid: e.target.checked })} /><span>Paid leave</span></label>
            <label className="field check"><input type="checkbox" checked={!!typeForm.needsDocument} onChange={(e) => setTypeForm({ ...typeForm, needsDocument: e.target.checked })} /><span>Needs a note for longer absences</span></label>
            <label className="field check"><input type="checkbox" checked={!!typeForm.active} onChange={(e) => setTypeForm({ ...typeForm, active: e.target.checked })} /><span>Active (can be requested)</span></label>
            <div className="form-actions"><button type="button" onClick={() => setTypeForm(null)}>Cancel</button><button className="primary">Save</button></div>
          </form>
        </Modal>
      )}
    </div>
  );
}
