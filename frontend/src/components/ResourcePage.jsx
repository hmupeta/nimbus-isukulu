import { ActionButton, IconAction } from "./Icon";
import { useCallback, useEffect, useRef, useState } from "react";
import apiClient from "../apiClient";
import { errorText } from "../format";
import { ErrorBox, InfoBox, Modal, PageHeader } from "./ui";

const show = (v) => (v === null || v === undefined || v === "" ? "—" : typeof v === "boolean" ? (v ? "Yes" : "No") : v);

/** One generic list + add/edit/delete screen, driven by a small config. Used for all setup data. */
export default function ResourcePage({
  title, subtitle, endpoint, columns, fields = [], canEdit = false, searchable = false,
  filters = [], itemName = "record", noDelete = false, rowActions = [],
}) {
  const [rows, setRows] = useState(null);
  const [search, setSearch] = useState("");
  const [fv, setFv] = useState({});
  const [options, setOptions] = useState({});
  const [form, setForm] = useState(null); // { id, values }
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const reqRef = useRef(0); // only the newest request may update the screen

  const load = useCallback(async () => {
    const id = ++reqRef.current;
    try {
      const params = { ...fv };
      if (search) params.search = search;
      const res = await apiClient.get(endpoint, { params });
      if (id !== reqRef.current) return;
      setRows(res.data);
      setError("");
    } catch (e) {
      if (id !== reqRef.current) return;
      setError(errorText(e));
      setRows([]);
    }
  }, [endpoint, search, fv]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    const sources = [...fields, ...filters.map((f) => ({ ...f, name: f.param }))].filter((f) => f.optionsFrom);
    sources.forEach(async (f) => {
      try {
        const res = await apiClient.get(f.optionsFrom, { params: f.optionsParams });
        const opts = res.data.map((x) => ({ value: x.id, label: f.optionLabel ? f.optionLabel(x) : x.name }));
        setOptions((o) => ({ ...o, [f.name]: opts }));
      } catch { /* the select simply stays empty */ }
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const optsFor = (f) => f.options || options[f.name] || [];

  function openCreate() {
    const values = {};
    fields.forEach((f) => { values[f.name] = f.default ?? (f.type === "checkbox" ? false : ""); });
    setFormError("");
    setForm({ id: null, values });
  }

  function openEdit(row) {
    const values = {};
    fields.forEach((f) => { values[f.name] = f.type === "password" ? "" : row[f.name] ?? (f.type === "checkbox" ? false : ""); });
    setFormError("");
    setForm({ id: row.id, values });
  }

  async function save(e) {
    e.preventDefault();
    setSaving(true);
    setFormError("");
    const payload = {};
    for (const f of fields) {
      let v = form.values[f.name];
      if (f.type === "password" && form.id && !v) continue;
      if (f.type === "checkbox") v = !!v;
      else if (v === "") v = ["select", "date", "number"].includes(f.type) ? null : "";
      if (f.type === "number" && v !== null) v = Number(v);
      payload[f.name] = v;
    }
    try {
      if (form.id) await apiClient.patch(`${endpoint}/${form.id}`, payload);
      else await apiClient.post(endpoint, payload);
      setForm(null);
      await load();
    } catch (err) {
      setFormError(errorText(err));
    } finally {
      setSaving(false);
    }
  }

  async function remove(row) {
    if (!window.confirm(`Delete this ${itemName}? This cannot be undone.`)) return;
    try {
      await apiClient.delete(`${endpoint}/${row.id}`);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function runAction(a, row) {
    setError(""); setNotice("");
    try { const msg = await a.run(row); if (msg) setNotice(msg); await load(); }
    catch (err) { setError(errorText(err)); }
  }

  const setVal = (name, v) => setForm((f) => ({ ...f, values: { ...f.values, [name]: v } }));

  return (
    <div className="page">
      <PageHeader title={title} subtitle={subtitle}>
        {canEdit && <ActionButton icon="plus" label={`Add ${itemName}`} tone="primary" onClick={openCreate} />}
      </PageHeader>

      {(searchable || filters.length > 0) && (
        <div className="filters">
          {searchable && (
            <input placeholder="Search…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
          )}
          {filters.map((f) => (
            <select key={f.param} aria-label={f.label} value={fv[f.param] || ""}
              onChange={(e) => setFv((x) => ({ ...x, [f.param]: e.target.value || undefined }))}>
              <option value="">{f.label}</option>
              {optsFor({ ...f, name: f.param }).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          ))}
        </div>
      )}

      <ErrorBox message={error} />
      <InfoBox message={notice} tone="warn" />

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((c) => <th key={c.label}>{c.label}</th>)}
              {canEdit && <th className="actions-col" />}
            </tr>
          </thead>
          <tbody>
            {rows === null && <tr><td colSpan={columns.length + 1} className="muted">Loading…</td></tr>}
            {rows && rows.length === 0 && (
              <tr><td colSpan={columns.length + 1} className="muted">Nothing here yet.{canEdit ? ` Use “Add ${itemName}” to create the first one.` : ""}</td></tr>
            )}
            {rows && rows.map((r) => (
              <tr key={r.id}>
                {columns.map((c) => <td key={c.label}>{c.render ? c.render(r) : show(r[c.key])}</td>)}
                {canEdit && (
                  <td className="actions-col">
                    {rowActions.map((a) => <ActionButton key={a.label} icon={a.icon || "key"} label={a.label} onClick={() => runAction(a, r)} />)}
                    <IconAction icon="edit" label="Edit" onClick={() => openEdit(r)} />
                    {!noDelete && <IconAction icon="trash" label="Delete" tone="danger" onClick={() => remove(r)} />}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {form && (
        <Modal title={`${form.id ? "Edit" : "Add"} ${itemName}`} onClose={() => setForm(null)}>
          <form onSubmit={save} className="form">
            {fields.map((f) => (
              <label key={f.name} className={`field${f.required && !(f.type === "password" && form.id) ? " required" : ""}${f.type === "checkbox" ? " check" : ""}`}>
                <span>{f.label}</span>
                {f.type === "select" ? (
                  <select value={form.values[f.name] ?? ""} onChange={(e) => setVal(f.name, e.target.value)} required={f.required}>
                    <option value="">{f.required ? "Choose…" : "— none —"}</option>
                    {optsFor(f).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                ) : f.type === "checkbox" ? (
                  <input type="checkbox" checked={!!form.values[f.name]} onChange={(e) => setVal(f.name, e.target.checked)} />
                ) : (
                  <input
                    type={f.type || "text"} step={f.type === "number" ? "any" : undefined}
                    value={form.values[f.name] ?? ""} required={f.required && !(f.type === "password" && form.id)}
                    placeholder={f.type === "password" && form.id ? "Leave blank to keep the current password" : ""}
                    onChange={(e) => setVal(f.name, e.target.value)}
                  />
                )}
                {f.help && <small className="muted">{f.help}</small>}
              </label>
            ))}
            <ErrorBox message={formError} />
            <div className="form-actions">
              <button type="button" onClick={() => setForm(null)}>Cancel</button>
              <button className="primary" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
