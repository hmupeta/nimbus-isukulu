import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const CHIP = { DRAFT: "chip-muted", APPROVED: "chip-warn", PAID: "chip-ok" };

/** Payroll: monthly runs and payslips, the staff register, and the statutory rates (admin). */
export default function PayrollPage({ me }) {
  const admin = me.role === "ADMIN";
  const [tab, setTab] = useState("runs");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  return (
    <div className="page">
      <PageHeader title="Payroll" subtitle="Monthly payroll with PAYE, NAPSA and NHIMA. Approved payslips are frozen; paid runs post to the books." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="tabs">
        <button className={tab === "runs" ? "active" : ""} onClick={() => setTab("runs")}>Monthly runs</button>
        {admin && <button className={tab === "staff" ? "active" : ""} onClick={() => setTab("staff")}>Staff register</button>}
        {admin && <button className={tab === "rates" ? "active" : ""} onClick={() => setTab("rates")}>Statutory rates</button>}
      </div>
      {tab === "runs" && <Runs admin={admin} setError={setError} setMsg={setMsg} />}
      {tab === "staff" && admin && <Staff setError={setError} setMsg={setMsg} />}
      {tab === "rates" && admin && <Rates setError={setError} setMsg={setMsg} />}
    </div>
  );
}

function Runs({ admin, setError, setMsg }) {
  const [runs, setRuns] = useState([]);
  const [open, setOpen] = useState(null);
  const [create, setCreate] = useState(null);
  const now = new Date();
  const load = () => apiClient.get("/payroll/runs").then((r) => setRuns(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  async function show(r) { const x = await apiClient.get(`/payroll/runs/${r.id}`); setOpen(x.data); }
  async function act(kind) {
    setError(""); setMsg("");
    try {
      const x = await apiClient.post(`/payroll/runs/${open.id}/${kind}`);
      setOpen(x.data); setMsg(kind === "approve" ? "Payroll approved. Payslips are now frozen." : "Payroll marked paid and posted to the books."); load();
    } catch (e) { setError(errorText(e)); }
  }
  async function createRun(e) {
    e.preventDefault(); setError("");
    try { const x = await apiClient.post("/payroll/runs", { year: create.year, month: create.month }); setCreate(null); setOpen(x.data); setMsg("Draft payroll created."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  const t = open?.payslips || [];
  const sum = (k) => t.reduce((s, p) => s + (Number(p[k]) || 0), 0);
  return (
    <>
      <div className="filters">
        {admin && <ActionButton icon="plus" label="New monthly payroll" tone="primary" onClick={() => setCreate({ year: now.getFullYear(), month: now.getMonth() + 1 })} />}
      </div>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Period</th><th>Status</th><th className="num">Net pay</th><th className="num">Employer cost</th><th>Rates used</th><th /></tr></thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id}><td>{MONTHS[r.periodMonth - 1]} {r.periodYear}</td><td><span className={`chip ${CHIP[r.status]}`}>{r.status.toLowerCase()}</span></td>
              <td className="num">{money(r.totalNet, "ZMW")}</td><td className="num">{money(r.totalEmployerCost, "ZMW")}</td><td className="muted">from {fmtDate(r.statutoryFrom)}</td>
              <td className="actions-col"><ActionButton icon="eye" label="Open" onClick={() => show(r)} /></td></tr>
          ))}
          {runs.length === 0 && <tr><td colSpan={6} className="muted">No payroll runs yet.</td></tr>}
        </tbody>
      </table></div>

      {open && (
        <div className="card spaced">
          <div className="card-head">
            <h3 style={{ margin: 0 }}>{MONTHS[open.periodMonth - 1]} {open.periodYear} · <span className={`chip ${CHIP[open.status]}`}>{open.status.toLowerCase()}</span></h3>
            <div>
              {admin && open.status === "DRAFT" && <ActionButton icon="check" label="Approve" tone="primary" onClick={() => act("approve")} />}
              {admin && open.status === "APPROVED" && <ActionButton icon="banknote" label="Mark paid" tone="primary" onClick={() => act("pay")} />}
            </div>
          </div>
          <div className="stats">
            <StatCard label="Gross pay" value={money(sum("gross"), "ZMW")} />
            <StatCard label="PAYE to ZRA" value={money(sum("paye"), "ZMW")} />
            <StatCard label="NAPSA (both sides)" value={money(sum("napsaEmployee") + sum("napsaEmployer"), "ZMW")} />
            <StatCard label="NHIMA (both sides)" value={money(sum("nhimaEmployee") + sum("nhimaEmployer"), "ZMW")} />
            <StatCard label="Net pay" value={money(sum("net"), "ZMW")} />
          </div>
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Staff</th><th className="num">Gross</th><th className="num">PAYE</th><th className="num">NAPSA</th><th className="num">NHIMA</th><th className="num">Other</th><th className="num">Net</th></tr></thead>
            <tbody>{t.map((p) => (
              <tr key={p.id}><td>{p.fullName} <span className="muted small">{p.staffNo}</span></td>
                <td className="num">{p.gross.toFixed(2)}</td><td className="num">{p.paye.toFixed(2)}</td><td className="num">{p.napsaEmployee.toFixed(2)}</td>
                <td className="num">{p.nhimaEmployee.toFixed(2)}</td><td className="num">{p.otherDeductions.reduce((s, o) => s + o.amount, 0).toFixed(2)}</td>
                <td className="num"><strong>{p.net.toFixed(2)}</strong></td></tr>
            ))}</tbody>
          </table></div>
          <p className="muted small">Figures use the rates in force on {fmtDate(open.statutoryFrom)}. Employer contributions are paid on top of gross pay.</p>
        </div>
      )}

      {create && (
        <Modal title="New monthly payroll" onClose={() => setCreate(null)}>
          <form className="form" onSubmit={createRun}>
            <div className="filters">
              <label className="field"><span>Month</span><select value={create.month} onChange={(e) => setCreate({ ...create, month: +e.target.value })}>{MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
              <label className="field"><span>Year</span><input type="number" value={create.year} onChange={(e) => setCreate({ ...create, year: +e.target.value })} /></label>
            </div>
            <p className="muted small">Creates a draft from every active staff member. You can approve it once it looks right.</p>
            <div className="form-actions"><button type="button" onClick={() => setCreate(null)}>Cancel</button><button className="primary">Create draft</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function Staff({ setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(null);
  const load = () => apiClient.get("/payroll/staff").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  const line = (k, v) => setForm({ ...form, [k]: v });
  const listSet = (k, i, field, v) => setForm({ ...form, [k]: form[k].map((x, j) => (j === i ? { ...x, [field]: v } : x)) });
  async function save(e) {
    e.preventDefault(); setError("");
    try {
      await apiClient.post("/payroll/staff", {
        staffNo: form.staffNo, fullName: form.fullName, basicSalary: Number(form.basicSalary),
        allowances: form.allowances.filter((a) => a.name && a.amount).map((a) => ({ name: a.name, amount: Number(a.amount), taxable: !!a.taxable })),
        otherDeductions: form.deductions.filter((d) => d.name && d.amount).map((d) => ({ name: d.name, amount: Number(d.amount) })),
        tpin: form.tpin, napsaNo: form.napsaNo, nhimaNo: form.nhimaNo,
      });
      setForm(null); setMsg("Staff member added."); load();
    } catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      <div className="filters"><ActionButton icon="plus" label="Add staff member" tone="primary" onClick={() => setForm({ staffNo: "", fullName: "", basicSalary: "", tpin: "", napsaNo: "", nhimaNo: "", allowances: [{ name: "", amount: "", taxable: true }], deductions: [{ name: "", amount: "" }] })} /></div>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Staff no.</th><th>Name</th><th className="num">Basic salary</th><th>Allowances</th><th>Deductions</th></tr></thead>
        <tbody>{rows.map((s) => (
          <tr key={s.id}><td>{s.staffNo}</td><td>{s.fullName}</td><td className="num">{s.basicSalary.toFixed(2)}</td>
            <td className="muted small">{s.allowances.map((a) => `${a.name} ${a.amount}${a.taxable ? "" : " (non-taxable)"}`).join(", ") || "—"}</td>
            <td className="muted small">{s.otherDeductions.map((d) => `${d.name} ${d.amount}`).join(", ") || "—"}</td></tr>
        ))}</tbody>
      </table></div>
      {form && (
        <Modal title="Add staff member" onClose={() => setForm(null)}>
          <form className="form" onSubmit={save}>
            <div className="filters">
              <label className="field required"><span>Staff no.</span><input value={form.staffNo} onChange={(e) => line("staffNo", e.target.value)} required /></label>
              <label className="field required" style={{ flex: 2 }}><span>Full name</span><input value={form.fullName} onChange={(e) => line("fullName", e.target.value)} required /></label>
            </div>
            <label className="field required"><span>Basic salary (ZMW a month)</span><input type="number" min="0" step="0.01" value={form.basicSalary} onChange={(e) => line("basicSalary", e.target.value)} required /></label>
            <span className="field"><span>Allowances</span></span>
            {form.allowances.map((a, i) => (
              <div key={i} className="filters">
                <input placeholder="Name" value={a.name} onChange={(e) => listSet("allowances", i, "name", e.target.value)} />
                <input type="number" placeholder="Amount" value={a.amount} onChange={(e) => listSet("allowances", i, "amount", e.target.value)} />
                <label className="field check"><input type="checkbox" checked={a.taxable} onChange={(e) => listSet("allowances", i, "taxable", e.target.checked)} /><span>Taxable</span></label>
              </div>
            ))}
            <button type="button" className="link" onClick={() => line("allowances", [...form.allowances, { name: "", amount: "", taxable: true }])}>+ add allowance</button>
            <span className="field"><span>Other deductions (e.g. staff loan)</span></span>
            {form.deductions.map((d, i) => (
              <div key={i} className="filters">
                <input placeholder="Name" value={d.name} onChange={(e) => listSet("deductions", i, "name", e.target.value)} />
                <input type="number" placeholder="Amount" value={d.amount} onChange={(e) => listSet("deductions", i, "amount", e.target.value)} />
              </div>
            ))}
            <button type="button" className="link" onClick={() => line("deductions", [...form.deductions, { name: "", amount: "" }])}>+ add deduction</button>
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Save</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function Rates({ setError, setMsg }) {
  const [r, setR] = useState(null);
  const load = () => apiClient.get("/payroll/statutory").then((x) => setR(x.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  if (!r) return null;
  const setBand = (i, k, v) => setR({ ...r, payeBands: r.payeBands.map((b, j) => (j === i ? { ...b, [k]: v } : b)) });
  async function save(confirm) {
    setError("");
    try {
      await apiClient.put("/payroll/statutory", { ...r, effectiveFrom: new Date().toISOString().slice(0, 10), confirm });
      setMsg(confirm ? "Rates saved and marked as confirmed." : "Rates saved. They are not yet marked as confirmed."); load();
    } catch (e) { setError(errorText(e)); }
  }
  return (
    <div className="card spaced">
      <div className="alert alert-warn">{r.sourceNote}{r.confirmedBy ? ` Confirmed by ${r.confirmedBy} on ${fmtDate(r.confirmedOn)}.` : " Not yet confirmed."} Check every figure against the ZRA, NAPSA and NHIMA publications before paying real salaries. Saving creates a new dated table; past payslips keep their rates.</div>
      <h3>PAYE bands (monthly)</h3>
      <table className="data-table"><thead><tr><th>From (ZMW)</th><th>To (ZMW, blank = no limit)</th><th>Rate %</th></tr></thead>
        <tbody>{r.payeBands.map((b, i) => (
          <tr key={i}><td><input type="number" value={b.from} onChange={(e) => setBand(i, "from", e.target.value)} /></td>
            <td><input type="number" value={b.to ?? ""} onChange={(e) => setBand(i, "to", e.target.value === "" ? null : e.target.value)} /></td>
            <td><input type="number" step="0.5" value={b.rate} onChange={(e) => setBand(i, "rate", e.target.value)} /></td></tr>
        ))}</tbody></table>
      <div className="filters" style={{ marginTop: 14 }}>
        {[["napsaEmployeeRate", "NAPSA employee %"], ["napsaEmployerRate", "NAPSA employer %"], ["napsaMonthlyCeiling", "NAPSA monthly ceiling (ZMW)"],
          ["nhimaEmployeeRate", "NHIMA employee %"], ["nhimaEmployerRate", "NHIMA employer %"]].map(([k, label]) => (
          <label key={k} className="field"><span>{label}</span><input type="number" step="0.01" value={r[k]} onChange={(e) => setR({ ...r, [k]: e.target.value })} /></label>
        ))}
      </div>
      <label className="field check"><input type="checkbox" checked={!!r.napsaDeductibleForPaye} onChange={(e) => setR({ ...r, napsaDeductibleForPaye: e.target.checked })} /><span>Deduct the employee's NAPSA before working out PAYE</span></label>
      <div className="form-actions">
        <button onClick={() => save(false)}>Save as draft rates</button>
        <button className="primary" onClick={() => save(true)}><Icon name="check" size={16} /> Save and mark confirmed</button>
      </div>
      <h3>History</h3>
      <ul className="plain-list">{r.history.map((h) => <li key={h.id}>From {fmtDate(h.effectiveFrom)} · NAPSA ceiling {h.napsaMonthlyCeiling} · {h.confirmedBy ? `confirmed by ${h.confirmedBy}` : "not confirmed"}</li>)}</ul>
    </div>
  );
}
