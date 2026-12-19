import { useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import Icon from "../components/Icon";
import { ActionButton } from "../components/Icon";
import { ErrorBox, InfoBox, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

const TABS = [
  ["income", "Income statement"], ["balance-sheet", "Balance sheet"], ["cash-flow", "Cash flow"], ["equity", "Changes in equity"],
  ["receivables-aging", "Receivables aging"], ["payables-aging", "Payables"], ["tax", "Tax summary"],
  ["budget-vs-actual", "Budget vs actual"], ["cash-runway", "Cash runway"],
];

/** The school's financial statements, built from the ledger. Every figure traces back to posted journal entries. */
export default function FinancialStatementsPage({ me }) {
  const today = new Date();
  const [tab, setTab] = useState("income");
  const [from, setFrom] = useState(`${today.getFullYear()}-01-01`);
  const [to, setTo] = useState(today.toISOString().slice(0, 10));
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const cur = me.currency || "ZMW";

  const latest = useRef(0);
  const [version, setVersion] = useState(0);   // bump to fetch the report again, e.g. after saving a budget
  useEffect(() => {
    const req = ++latest.current;               // only the newest request may update the screen
    setError(""); setData(null);
    const params = tab === "balance-sheet" || tab === "receivables-aging" || tab === "payables-aging" || tab === "cash-runway"
      ? { as_of: to, year: from.slice(0, 4) }
      : { from, to, year: from.slice(0, 4) };
    apiClient.get(`/accounting/reports/${tab}`, { params })
      .then((r) => { if (req === latest.current) setData({ tab, body: r.data }); })
      .catch((e) => { if (req === latest.current) setError(errorText(e)); });
  }, [tab, from, to, version]);
  const d = data && data.tab === tab ? data.body : null;   // never show another tab's figures

  return (
    <div className="page statements">
      <PageHeader title="Financial statements" subtitle="Income, financial position, cash, equity, receivables, payables and tax. Each figure comes from posted ledger entries.">
        <button onClick={() => window.print()} className="no-print"><Icon name="download" size={16} /> Print</button>
      </PageHeader>
      <div className="filters no-print">
        <label className="field"><span>From</span><input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
        <label className="field"><span>To / as at</span><input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
      </div>
      <div className="tabs no-print">{TABS.map(([k, l]) => <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>)}</div>
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      {!d && !error && <p className="muted">Loading…</p>}
      {d && tab === "income" && <Income d={d} cur={cur} />}
      {d && tab === "balance-sheet" && <BalanceSheet d={d} cur={cur} />}
      {d && tab === "cash-flow" && <CashFlow d={d} cur={cur} />}
      {d && tab === "equity" && <Equity d={d} cur={cur} />}
      {d && tab === "receivables-aging" && <Receivables d={d} cur={cur} />}
      {d && tab === "payables-aging" && <Payables d={d} cur={cur} />}
      {d && tab === "tax" && <Tax d={d} cur={cur} />}
      {d && tab === "budget-vs-actual" && <Budget d={d} cur={cur} year={from.slice(0, 4)} setError={setError} setMsg={setMsg} reload={() => setVersion((v) => v + 1)} />}
      {d && tab === "cash-runway" && <Runway d={d} cur={cur} />}
    </div>
  );
}

const Table = ({ head, rows, total }) => (
  <div className="table-wrap"><table className="data-table">
    <thead><tr>{head.map((h, i) => <th key={i} className={i > 0 ? "num" : ""}>{h}</th>)}</tr></thead>
    <tbody>
      {rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className={j > 0 ? "num" : ""}>{c}</td>)}</tr>)}
      {rows.length === 0 && <tr><td colSpan={head.length} className="muted">Nothing to show for this period.</td></tr>}
      {total && <tr className="total-row">{total.map((c, j) => <td key={j} className={j > 0 ? "num" : ""}><strong>{c}</strong></td>)}</tr>}
    </tbody>
  </table></div>
);
const Note = ({ children }) => children ? <p className="muted small">{children}</p> : null;

function Income({ d, cur }) {
  return (<>
    <div className="stats"><StatCard label="Total income" value={money(d.totalRevenue, cur)} /><StatCard label="Total expenses" value={money(d.totalExpenses, cur)} />
      <StatCard label={d.surplus >= 0 ? "Surplus" : "Deficit"} value={money(Math.abs(d.surplus), cur)} /></div>
    <h3>Income</h3><Table head={["Account", "Amount"]} rows={d.revenue.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total income", money(d.totalRevenue, cur)]} />
    <h3>Expenses</h3><Table head={["Account", "Amount"]} rows={d.expenses.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total expenses", money(d.totalExpenses, cur)]} />
    <Note>{d.note}</Note>
  </>);
}

function BalanceSheet({ d, cur }) {
  return (<>
    <div className={`alert ${d.balanced ? "alert-info" : "alert-error"}`}>{d.balanced ? "Balanced: assets equal liabilities plus equity." : `Does not balance. Difference: ${money(d.difference, cur)}. Check the journal.`} As at {fmtDate(d.asOf)}.</div>
    <div className="grid-2">
      <div><h3>Assets</h3><Table head={["Account", "Amount"]} rows={d.assets.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total assets", money(d.totalAssets, cur)]} /></div>
      <div><h3>Liabilities</h3><Table head={["Account", "Amount"]} rows={d.liabilities.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total liabilities", money(d.totalLiabilities, cur)]} />
        <h3>Equity</h3><Table head={["Account", "Amount"]} rows={d.equity.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total equity", money(d.totalEquity, cur)]} /></div>
    </div>
  </>);
}

function CashFlow({ d, cur }) {
  return (<>
    <div className="stats"><StatCard label="Opening cash" value={money(d.openingCash, cur)} /><StatCard label="Net change" value={money(d.netChange, cur)} /><StatCard label="Closing cash" value={money(d.closingCash, cur)} /></div>
    <h3>Operating activities</h3><Table head={["Source", "Cash in / (out)"]} rows={d.operating.map((r) => [r.name, money(r.amount, cur)])} total={["Net cash from operating activities", money(d.netOperating, cur)]} />
    <Note>{d.note}</Note>
  </>);
}

function Equity({ d, cur }) {
  return (<>
    <Table head={["", "Amount"]} rows={[
      ["Equity at start of period", money(d.opening, cur)], ["Surplus for the period", money(d.surplusForPeriod, cur)],
      ["Other movements", money(d.otherMovements, cur)]]} total={["Equity at end of period", money(d.closing, cur)]} />
    <Note>{d.note}</Note>
  </>);
}

function Receivables({ d, cur }) {
  return (<>
    <div className="stats">{d.buckets.map((b) => <StatCard key={b.name} label={b.name} value={money(b.amount, cur)} />)}</div>
    <h3>Owed by student</h3><Table head={["Student", "Owed"]} rows={d.students.map((s) => [s.name, money(s.owed, cur)])} total={["Total receivable", money(d.total, cur)]} />
  </>);
}

function Payables({ d, cur }) {
  return (<>
    <Table head={["Account", "Owed"]} rows={d.items.map((r) => [`${r.code} ${r.name}`, money(r.amount, cur)])} total={["Total owed", money(d.total, cur)]} />
    <Note>{d.note}</Note>
  </>);
}

function Tax({ d, cur }) {
  return (<>
    <div className="stats"><StatCard label="Gross pay in period" value={money(d.grossPay, cur)} /></div>
    <Table head={["Liability", "Opening", "Accrued", "Remitted", "Closing owed"]} rows={d.items.map((i) => [i.name, money(i.openingOwed, cur), money(i.accrued, cur), money(i.remitted, cur), money(i.closingOwed, cur)])} />
    <Note>{d.note}</Note>
  </>);
}

function Budget({ d, cur, year, setError, setMsg, reload }) {
  const [f, setF] = useState({ account_code: "4010", amount: "" });
  async function save(e) {
    e.preventDefault(); setError(""); setMsg("");
    try { await apiClient.put("/accounting/budgets", { ...f, year: Number(year) }); setMsg("Budget saved."); setF({ ...f, amount: "" }); reload(); }
    catch (err) { setError(errorText(err)); }
  }
  return (<>
    <Table head={["Account", "Budget", "Actual", "Variance", ""]} rows={d.rows.map((r) => [`${r.code} ${r.name}`, money(r.budget, cur), money(r.actual, cur), money(r.variance, cur), r.favourable ? "on plan" : "off plan"])} />
    <form className="card form spaced no-print" onSubmit={save}>
      <h3><Icon name="plus" size={18} /> Set a budget for {year}</h3>
      <div className="filters">
        <label className="field"><span>Account code</span><input value={f.account_code} onChange={(e) => setF({ ...f, account_code: e.target.value })} /></label>
        <label className="field"><span>Budget amount</span><input type="number" min="0" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} required /></label>
        <ActionButton icon="check" label="Save budget" tone="primary" />
      </div>
      <small className="muted">Income accounts start with 4 (tuition 4010), expense accounts with 5 (e.g. salaries 5000).</small>
    </form>
  </>);
}

function Runway({ d, cur }) {
  return (<>
    <div className="stats"><StatCard label="Cash today" value={money(d.cashBalance, cur)} /><StatCard label="Average monthly net flow" value={money(d.averageMonthlyNetFlow, cur)} />
      <StatCard label="Runway" value={d.runwayMonths == null ? "No limit" : `${d.runwayMonths} months`} /></div>
    <p>{d.message}</p>
  </>);
}
