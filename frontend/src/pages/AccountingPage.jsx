import { ActionButton, IconAction } from "../components/Icon";
import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import { Badge, ErrorBox, InfoBox, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

const TABS = [["trial", "Trial balance"], ["journal", "Journal"], ["manual", "New journal"], ["ledger", "Account statement"]];

/** Double-entry books. Every invoice and payment posts here automatically. Entries are never edited or deleted. */
export default function AccountingPage({ me }) {
  const [tab, setTab] = useState("trial");
  const [error, setError] = useState("");
  return (
    <div className="page">
      <PageHeader title="Accounting" subtitle="Double-entry books. Every invoice and payment posts here. Mistakes are corrected by reversing entries, never by deleting." />
      <ErrorBox message={error} />
      <div className="tabs">{TABS.map(([k, l]) => <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === "trial" && <TrialBalance setError={setError} currency={me.currency} />}
      {tab === "journal" && <Journal setError={setError} />}
      {tab === "manual" && <ManualJournal setError={setError} onSaved={() => setTab("journal")} />}
      {tab === "ledger" && <Statement setError={setError} currency={me.currency} />}
    </div>
  );
}

function TrialBalance({ setError, currency }) {
  const [tb, setTb] = useState(null);
  useEffect(() => { apiClient.get("/accounting/trial-balance").then((r) => setTb(r.data)).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  if (!tb) return null;
  const f = (n) => (n ? money(n, currency) : "—");
  return (
    <>
      <div className="stats">
        <StatCard label="Total debits" value={money(tb.totalDebit, currency)} />
        <StatCard label="Total credits" value={money(tb.totalCredit, currency)} />
        <StatCard label="Books" value={tb.balanced ? "Balanced" : "NOT balanced"} />
      </div>
      {!tb.balanced && <InfoBox tone="warn" message="The books do not balance. Tell the platform administrator straight away." />}
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Code</th><th>Account</th><th>Type</th><th className="num">Debit</th><th className="num">Credit</th><th className="num">Balance</th></tr></thead>
        <tbody>
          {tb.rows.map((r) => (
            <tr key={r.code}><td>{r.code}</td><td>{r.name}</td><td className="muted">{r.kind}</td>
              <td className="num">{f(r.debit)}</td><td className="num">{f(r.credit)}</td><td className="num"><strong>{f(r.balance)}</strong></td></tr>
          ))}
        </tbody>
      </table></div>
    </>
  );
}

function Journal({ setError }) {
  const [rows, setRows] = useState(null);
  const [source, setSource] = useState("");
  const load = () => apiClient.get("/accounting/journal", { params: source ? { source } : {} })
    .then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, [source]); // eslint-disable-line
  async function reverse(e) {
    const reason = window.prompt(`Why reverse ${e.number}? A reversing entry will be posted; the original stays on record.`);
    if (!reason) return;
    try { await apiClient.post(`/accounting/journal/${e.id}/reverse`, { reason }); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      <div className="filters">
        <select aria-label="Source" value={source} onChange={(e) => setSource(e.target.value)}>
          <option value="">All entries</option><option value="INVOICE">Invoices</option><option value="PAYMENT">Payments</option>
          <option value="REVERSAL">Reversals</option><option value="MANUAL">Manual</option>
        </select>
      </div>
      {rows?.map((e) => (
        <div key={e.id} className="card spaced">
          <div className="card-head">
            <div><strong>{e.number}</strong> · {fmtDate(e.date)} · {e.description}{e.reverses && <span className="muted"> (reverses {e.reverses})</span>}</div>
            <div>
              <Badge status={e.source === "REVERSAL" ? "FAILED" : e.source === "MANUAL" ? "PENDING" : "SUCCEEDED"} />
              {e.source !== "REVERSAL" && <ActionButton icon="undo" label="Reverse" tone="danger" onClick={() => reverse(e)} />}
            </div>
          </div>
          <table className="data-table plain"><thead><tr><th>Account</th><th>Memo</th><th className="num">Debit</th><th className="num">Credit</th></tr></thead>
            <tbody>{e.lines.map((l, i) => (
              <tr key={i}><td>{l.account} {l.accountName}</td><td className="muted">{l.memo}</td>
                <td className="num">{l.debit ? l.debit.toFixed(2) : ""}</td><td className="num">{l.credit ? l.credit.toFixed(2) : ""}</td></tr>
            ))}</tbody></table>
        </div>
      ))}
      {rows?.length === 0 && <p className="muted">No entries yet. Entries appear when invoices are generated and payments are recorded.</p>}
    </>
  );
}

function ManualJournal({ setError, onSaved }) {
  const [accounts, setAccounts] = useState([]);
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [description, setDescription] = useState("");
  const [lines, setLines] = useState([{ account: "", debit: "", credit: "", memo: "" }, { account: "", debit: "", credit: "", memo: "" }]);
  useEffect(() => { apiClient.get("/accounting/accounts").then((r) => setAccounts(r.data)).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  const set = (i, k, v) => setLines(lines.map((l, j) => (j === i ? { ...l, [k]: v } : l)));
  const dr = lines.reduce((s, l) => s + (Number(l.debit) || 0), 0);
  const cr = lines.reduce((s, l) => s + (Number(l.credit) || 0), 0);
  const balanced = dr > 0 && Math.abs(dr - cr) < 0.005;

  async function save(e) {
    e.preventDefault(); setError("");
    try {
      await apiClient.post("/accounting/journal", { date, description, lines: lines.filter((l) => l.account) });
      setDescription(""); setLines([{ account: "", debit: "", credit: "", memo: "" }, { account: "", debit: "", credit: "", memo: "" }]);
      onSaved();
    } catch (err) { setError(errorText(err)); }
  }
  return (
    <form className="card form" onSubmit={save}>
      <InfoBox message="Use this for entries that do not come from invoices or payments, such as bank charges or a correction. Debits must equal credits, or the entry is not saved." />
      <div className="filters">
        <label className="field"><span>Date</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></label>
        <label className="field" style={{ flex: 1 }}><span>What is this for?</span><input value={description} onChange={(e) => setDescription(e.target.value)} required /></label>
      </div>
      <table className="data-table"><thead><tr><th>Account</th><th>Debit</th><th>Credit</th><th>Memo</th><th /></tr></thead>
        <tbody>{lines.map((l, i) => (
          <tr key={i}>
            <td><select value={l.account} onChange={(e) => set(i, "account", e.target.value)} required>
              <option value="">Choose…</option>{accounts.map((a) => <option key={a.code} value={a.code}>{a.code} {a.name}</option>)}</select></td>
            <td><input type="number" step="0.01" min="0" value={l.debit} onChange={(e) => set(i, "debit", e.target.value)} /></td>
            <td><input type="number" step="0.01" min="0" value={l.credit} onChange={(e) => set(i, "credit", e.target.value)} /></td>
            <td><input value={l.memo} onChange={(e) => set(i, "memo", e.target.value)} /></td>
            <td>{lines.length > 2 && <IconAction icon="trash" label="Remove line" tone="danger" onClick={() => setLines(lines.filter((_, j) => j !== i))} />}</td>
          </tr>
        ))}</tbody></table>
      <div className="form-actions">
        <ActionButton icon="plus" label="Add line" onClick={() => setLines([...lines, { account: "", debit: "", credit: "", memo: "" }])} />
        <span className={balanced ? "text-green" : "text-red"}>Debits {dr.toFixed(2)} · Credits {cr.toFixed(2)} {balanced ? "· balanced" : "· not balanced yet"}</span>
        <button className="primary" disabled={!balanced || !description}>Post journal</button>
      </div>
    </form>
  );
}

function Statement({ setError, currency }) {
  const [accounts, setAccounts] = useState([]);
  const [code, setCode] = useState("1100");
  const [st, setSt] = useState(null);
  useEffect(() => { apiClient.get("/accounting/accounts").then((r) => setAccounts(r.data)).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  useEffect(() => { if (code) apiClient.get(`/accounting/ledger/${code}`).then((r) => setSt(r.data)).catch((e) => setError(errorText(e))); }, [code]); // eslint-disable-line
  return (
    <>
      <div className="filters">
        <select aria-label="Account" value={code} onChange={(e) => setCode(e.target.value)}>
          {accounts.map((a) => <option key={a.code} value={a.code}>{a.code} {a.name}</option>)}
        </select>
        {st && <strong>Closing balance: {money(st.closing, currency)}</strong>}
      </div>
      {st && <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Date</th><th>Entry</th><th>Description</th><th>Memo</th><th className="num">Debit</th><th className="num">Credit</th><th className="num">Balance</th></tr></thead>
        <tbody>
          {st.rows.map((r, i) => (
            <tr key={i}><td>{fmtDate(r.date)}</td><td>{r.number}</td><td>{r.description}</td><td className="muted">{r.memo}</td>
              <td className="num">{r.debit ? r.debit.toFixed(2) : ""}</td><td className="num">{r.credit ? r.credit.toFixed(2) : ""}</td><td className="num">{r.balance.toFixed(2)}</td></tr>
          ))}
          {st.rows.length === 0 && <tr><td colSpan={7} className="muted">No movements on this account yet.</td></tr>}
        </tbody>
      </table></div>}
    </>
  );
}
