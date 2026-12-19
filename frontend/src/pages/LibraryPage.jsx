import { useEffect, useState } from "react";
import apiClient from "../apiClient";
import Icon, { ActionButton, IconAction } from "../components/Icon";
import { ErrorBox, InfoBox, Modal, PageHeader, StatCard } from "../components/ui";
import { errorText, fmtDate, money } from "../format";

/** The library desk: catalogue, issuing and returns with fines, reservations, and the lending rules. */
export default function LibraryPage({ me }) {
  const manage = ["ADMIN", "HEADMASTER"].includes(me.role);
  const [tab, setTab] = useState("catalogue");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  return (
    <div className="page">
      <PageHeader title="Library" subtitle="The catalogue, loans and returns, late fines, and reservations for books on loan." />
      <ErrorBox message={error} /><InfoBox tone="success" message={msg} />
      <div className="tabs">
        <button className={tab === "catalogue" ? "active" : ""} onClick={() => setTab("catalogue")}>Catalogue</button>
        {manage && <button className={tab === "loans" ? "active" : ""} onClick={() => setTab("loans")}>Issue & return</button>}
        <button className={tab === "reservations" ? "active" : ""} onClick={() => setTab("reservations")}>Reservations</button>
        {manage && <button className={tab === "rules" ? "active" : ""} onClick={() => setTab("rules")}>Lending rules</button>}
      </div>
      {tab === "catalogue" && <Catalogue manage={manage} setError={setError} setMsg={setMsg} />}
      {tab === "loans" && manage && <Loans setError={setError} setMsg={setMsg} />}
      {tab === "reservations" && <Reservations manage={manage} setError={setError} setMsg={setMsg} />}
      {tab === "rules" && manage && <Rules setError={setError} setMsg={setMsg} />}
    </div>
  );
}

function Catalogue({ manage, setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");
  const [form, setForm] = useState(null);
  const load = () => apiClient.get("/library/books", { params: q ? { q } : {} }).then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, [q]); // eslint-disable-line
  async function save(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/library/books", form); setForm(null); setMsg("Book added to the catalogue."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      <div className="filters">
        <input placeholder="Search title, author or ISBN" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: 1 }} />
        {manage && <ActionButton icon="plus" label="Add a book" tone="primary" onClick={() => setForm({ title: "", author: "", isbn: "", category: "", copies: 1 })} />}
      </div>
      <div className="card-grid">{rows.map((b) => (
        <div key={b.id} className="card book-card">
          <div className="book-spine"><Icon name="book" size={20} /></div>
          <div><strong>{b.title}</strong><div className="muted small">{b.author || "Unknown author"}{b.category ? ` · ${b.category}` : ""}</div>
            <div className="small" style={{ marginTop: 6 }}><span className={`chip ${b.onShelf > 0 ? "chip-ok" : "chip-warn"}`}>{b.onShelf} of {b.copies} on the shelf</span></div></div>
        </div>
      ))}{rows.length === 0 && <p className="muted">No books match.</p>}</div>
      {form && (
        <Modal title="Add a book" onClose={() => setForm(null)}>
          <form className="form" onSubmit={save}>
            <label className="field required"><span>Title</span><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required /></label>
            <label className="field"><span>Author</span><input value={form.author} onChange={(e) => setForm({ ...form, author: e.target.value })} /></label>
            <div className="filters"><label className="field"><span>ISBN</span><input value={form.isbn} onChange={(e) => setForm({ ...form, isbn: e.target.value })} /></label>
              <label className="field"><span>Category</span><input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></label></div>
            <label className="field required"><span>Copies</span><input type="number" min="1" value={form.copies} onChange={(e) => setForm({ ...form, copies: e.target.value })} required /></label>
            <div className="form-actions"><button type="button" onClick={() => setForm(null)}>Cancel</button><button className="primary">Add</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function Loans({ setError, setMsg }) {
  const [loans, setLoans] = useState([]);
  const [books, setBooks] = useState([]);
  const [students, setStudents] = useState([]);
  const [form, setForm] = useState({ bookId: "", studentId: "" });
  const load = () => apiClient.get("/library/loans", { params: { open: "1" } }).then((r) => setLoans(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); apiClient.get("/library/books").then((r) => setBooks(r.data)); apiClient.get("/students").then((r) => setStudents(r.data)); }, []); // eslint-disable-line
  async function issue(e) {
    e.preventDefault(); setError("");
    try { await apiClient.post("/library/loans", form); setMsg("Book issued. It is due back in the loan period."); setForm({ bookId: "", studentId: "" }); load(); }
    catch (err) { setError(errorText(err)); }
  }
  async function back(l) {
    setError("");
    try { const r = await apiClient.post(`/library/loans/${l.id}/return`); setMsg(r.data.fine > 0 ? `Returned. Late fine of ${money(r.data.fine, "ZMW")} added to the student's invoice.` : "Returned on time."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <>
      <form className="card form spaced" onSubmit={issue}>
        <h3><Icon name="plus" size={18} /> Issue a book</h3>
        <div className="filters">
          <label className="field required" style={{ flex: 2 }}><span>Book</span><select value={form.bookId} onChange={(e) => setForm({ ...form, bookId: e.target.value })} required><option value="">Choose…</option>{books.filter((b) => b.onShelf > 0).map((b) => <option key={b.id} value={b.id}>{b.title} ({b.onShelf} free)</option>)}</select></label>
          <label className="field required" style={{ flex: 2 }}><span>Student</span><select value={form.studentId} onChange={(e) => setForm({ ...form, studentId: e.target.value })} required><option value="">Choose…</option>{students.map((s) => <option key={s.id} value={s.id}>{s.firstName} {s.lastName}</option>)}</select></label>
          <button className="primary" disabled={!form.bookId || !form.studentId}>Issue</button>
        </div>
      </form>
      <h2>Books out</h2>
      <div className="table-wrap"><table className="data-table">
        <thead><tr><th>Book</th><th>Borrower</th><th>Issued</th><th>Due</th><th>Status</th><th /></tr></thead>
        <tbody>{loans.map((l) => (
          <tr key={l.id}><td>{l.book}</td><td>{l.borrower}</td><td>{fmtDate(l.issuedOn)}</td><td>{fmtDate(l.dueOn)}</td>
            <td>{l.overdue ? <span className="chip chip-bad">overdue</span> : <span className="chip chip-ok">on time</span>}</td>
            <td className="actions-col"><ActionButton icon="undo" label="Return" tone="primary" onClick={() => back(l)} /></td></tr>
        ))}{loans.length === 0 && <tr><td colSpan={6} className="muted">Nothing is out on loan.</td></tr>}</tbody>
      </table></div>
    </>
  );
}

function Reservations({ manage, setError, setMsg }) {
  const [rows, setRows] = useState([]);
  const load = () => apiClient.get("/library/reservations").then((r) => setRows(r.data)).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  async function cancel(r) {
    try { await apiClient.post(`/library/reservations/${r.id}/cancel`); setMsg("Reservation cancelled."); load(); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="table-wrap"><table className="data-table">
      <thead><tr><th>Book</th><th>Waiting</th><th>Status</th><th /></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r.id}><td>{r.book}</td><td>{r.borrower}</td>
          <td>{r.status === "READY" ? <span className="chip chip-ok">ready to collect</span> : <span className="chip chip-muted">waiting</span>}</td>
          <td className="actions-col">{manage && <IconAction icon="x" label="Cancel reservation" tone="danger" onClick={() => cancel(r)} />}</td></tr>
      ))}{rows.length === 0 && <tr><td colSpan={4} className="muted">No reservations.</td></tr>}</tbody>
    </table></div>
  );
}

function Rules({ setError, setMsg }) {
  const [s, setS] = useState(null);
  useEffect(() => { apiClient.get("/library/settings").then((r) => setS(r.data)).catch((e) => setError(errorText(e))); }, []); // eslint-disable-line
  if (!s) return null;
  async function save() {
    try { const r = await apiClient.put("/library/settings", { loanDays: s.loanDays, finePerDay: s.finePerDay, maxFine: s.maxFine, maxLoans: s.maxLoans }); setS(r.data); setMsg("Lending rules saved."); }
    catch (err) { setError(errorText(err)); }
  }
  return (
    <div className="card form">
      <label className="field"><span>Loan period (days)</span><input type="number" min="1" value={s.loanDays} onChange={(e) => setS({ ...s, loanDays: e.target.value })} /></label>
      <label className="field"><span>Fine per late day (ZMW)</span><input type="number" min="0" step="0.5" value={s.finePerDay} onChange={(e) => setS({ ...s, finePerDay: e.target.value })} /></label>
      <label className="field"><span>Most a single fine can reach (ZMW)</span><input type="number" min="0" value={s.maxFine} onChange={(e) => setS({ ...s, maxFine: e.target.value })} /></label>
      <label className="field"><span>Most books one borrower can have out</span><input type="number" min="1" value={s.maxLoans} onChange={(e) => setS({ ...s, maxLoans: e.target.value })} /></label>
      <div className="form-actions"><button className="primary" onClick={save}>Save rules</button></div>
    </div>
  );
}
