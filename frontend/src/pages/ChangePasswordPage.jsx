import { useState } from "react";
import apiClient from "../apiClient";
import { ErrorBox, InfoBox, PageHeader } from "../components/ui";
import { errorText } from "../format";

/** Used two ways: forced (temporary password) before the app opens, or voluntary from the top bar. */
export default function ChangePasswordPage({ forced = false, onDone }) {
  const [v, setV] = useState({ currentPassword: "", newPassword: "", confirm: "" });
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (v.newPassword !== v.confirm) { setError("The two new passwords do not match."); return; }
    setBusy(true);
    try {
      await apiClient.post("/me/password", { currentPassword: v.currentPassword, newPassword: v.newPassword });
      setDone(true);
      setV({ currentPassword: "", newPassword: "", confirm: "" });
      if (onDone) onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  const form = (
    <form className="card form" onSubmit={submit} style={{ maxWidth: 440 }}>
      {forced && <h1 style={{ fontSize: 22 }}>Choose a new password</h1>}
      {forced && <p className="muted">Your account is using a temporary password. Choose your own to continue.</p>}
      <label className="field required"><span>Current password</span>
        <input type="password" autoComplete="current-password" value={v.currentPassword} onChange={set("currentPassword")} required /></label>
      <label className="field required"><span>New password</span>
        <input type="password" autoComplete="new-password" value={v.newPassword} onChange={set("newPassword")} required />
        <small className="muted">At least 8 characters. Not just numbers.</small></label>
      <label className="field required"><span>Confirm new password</span>
        <input type="password" autoComplete="new-password" value={v.confirm} onChange={set("confirm")} required /></label>
      <ErrorBox message={error} />
      {done && !forced && <InfoBox tone="success" message="Your password was changed." />}
      <div className="form-actions"><button className="primary" disabled={busy}>Change password</button></div>
    </form>
  );
  if (forced) return form;
  return <div className="page"><PageHeader title="Change password" />{form}</div>;
}
