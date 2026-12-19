import { useState } from "react";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { download, saveText } from "../download";
import { errorText } from "../format";

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** Admin: load many students (with guardians) or staff at once from a spreadsheet. Check first, then import. */
export default function ImportPage() {
  const [kind, setKind] = useState("students");
  const [file, setFile] = useState(null);
  const [logins, setLogins] = useState(true);
  const [check, setCheck] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const reset = (k) => { setKind(k); setFile(null); setCheck(null); setResult(null); setError(""); };

  async function send(dry) {
    setBusy(true); setError("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("dry_run", dry ? "true" : "false");
    fd.append("create_parent_logins", logins ? "true" : "false");
    try {
      const r = await apiClient.post(`/import/${kind}`, fd);
      if (dry) { setCheck(r.data); setResult(null); } else { setResult(r.data); setCheck(null); setFile(null); }
    } catch (e) {
      if (e.response?.data?.errors) setCheck({ errors: e.response.data.errors, total_rows: 0 });
      setError(errorText(e));
    } finally { setBusy(false); }
  }

  const credsCsv = (rows) => "email,name,role,temporary password\n" +
    rows.map((c) => [c.email, c.fullName, c.role, c.temporaryPassword].map((x) => `"${String(x).replace(/"/g, '""')}"`).join(",")).join("\n");

  const ok = check && check.errors.length === 0 && (check.toCreate ?? 0) + (check.toUpdate ?? 0) > 0;
  return (
    <div className="page">
      <PageHeader title="Bulk import" subtitle="Load many students or staff at once from a spreadsheet instead of typing them in one by one." />
      <div className="tabs">
        <button className={kind === "students" ? "active" : ""} onClick={() => reset("students")}>Students & guardians</button>
        <button className={kind === "staff" ? "active" : ""} onClick={() => reset("staff")}>Staff & parent accounts</button>
      </div>

      <div className="card spaced">
        <ol className="steps">
          <li>Download the template and fill it in (Excel or a .csv). Keep the column headings.</li>
          <li>{kind === "students"
            ? "Create the classes first. Each student's class must already exist. Format phone numbers as Text in Excel so the leading 0 stays."
            : "Roles: ADMIN, HEADMASTER, TEACHER, FINANCE or PARENT. Leave the password blank to generate a temporary one."}</li>
          <li>Choose the file and press “Check file”. Nothing is saved yet. Every problem is listed with its row number.</li>
          <li>When the check is clean, press “Import now”.</li>
        </ol>
        <div className="filters">
          <button onClick={() => download(`/import/templates/${kind}`, {}, `${kind}-import-template.csv`).catch((e) => setError(errorText(e)))}>Download template</button>
        </div>
        <label className="field"><span>Choose a .csv or .xlsx file</span>
          <input type="file" accept=".csv,.xlsx" onChange={(e) => { setFile(e.target.files[0] || null); setCheck(null); setResult(null); setError(""); }} /></label>
        {kind === "students" && (
          <label className="field check"><input type="checkbox" checked={logins} onChange={(e) => setLogins(e.target.checked)} />
            <span>Create a parent login for every guardian that has an email address</span></label>
        )}
        <div className="form-actions">
          <button disabled={!file || busy} onClick={() => send(true)}>Check file</button>
          {ok && <button className="primary" disabled={busy} onClick={() => send(false)}>Import now</button>}
        </div>
      </div>

      <ErrorBox message={error} />

      {check && check.errors.length === 0 && (
        <InfoBox tone="success" message={kind === "students"
          ? `No problems found. This file will create ${plural(check.toCreate, "new student", "new students")} and update ${plural(check.toUpdate, "existing student", "existing students")}, adding ${plural(check.guardiansToCreate, "new guardian", "new guardians")}${logins ? ` and ${plural(check.parentLoginsToCreate, "parent login", "parent logins")}` : ""}.`
          : `No problems found. This file will create ${plural(check.toCreate, "new account", "new accounts")}.`} />
      )}
      {check && check.errors.length > 0 && (
        <>
          <InfoBox tone="warn" message={`${plural(check.errors.length, "problem", "problems")} found. Fix them in your file and check it again. Nothing has been imported.`} />
          <div className="table-wrap"><table className="data-table">
            <thead><tr><th>Row</th><th>Problem</th></tr></thead>
            <tbody>{check.errors.map((e, i) => <tr key={i}><td>{e.row}</td><td>{e.message}</td></tr>)}</tbody>
          </table></div>
        </>
      )}
      {check?.preview?.length > 0 && check.errors.length === 0 && (
        <div className="table-wrap" style={{ marginTop: 12 }}><table className="data-table">
          <thead><tr><th>Row</th>{kind === "students" ? <><th>Admission no.</th><th>Name</th><th>Class</th><th>Guardian</th></> : <><th>Name</th><th>Email</th><th>Role</th></>}<th>Action</th></tr></thead>
          <tbody>{check.preview.map((p) => (
            <tr key={p.row}><td>{p.row}</td>
              {kind === "students" ? <><td>{p.admissionNo}</td><td>{p.name}</td><td>{p.className || "—"}</td><td>{p.guardian || "—"}</td></> : <><td>{p.name}</td><td>{p.email}</td><td>{p.role}</td></>}
              <td>{p.action || "create"}</td></tr>))}</tbody>
        </table></div>
      )}

      {result && (
        <>
          <InfoBox tone="success" message={kind === "students"
            ? `Import complete: ${plural(result.created, "student", "students")} created, ${result.updated} updated, ${plural(result.guardiansCreated, "guardian", "guardians")} added, ${plural(result.parentLoginsCreated, "parent login", "parent logins")} created.`
            : `Import complete: ${plural(result.created, "account", "accounts")} created.`} />
          {result.credentials?.length > 0 && (
            <div className="card spaced">
              <h3>Temporary passwords</h3>
              <p className="muted">Shown only once. Download this list and hand each person their password. They must choose their own at first login.</p>
              <div className="table-wrap"><table className="data-table">
                <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Temporary password</th></tr></thead>
                <tbody>{result.credentials.map((c) => <tr key={c.email}><td>{c.fullName}</td><td>{c.email}</td><td>{c.role}</td><td><code>{c.temporaryPassword}</code></td></tr>)}</tbody>
              </table></div>
              <div className="form-actions"><button className="primary" onClick={() => saveText(credsCsv(result.credentials), "temporary-passwords.csv")}>Download list (CSV)</button></div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
