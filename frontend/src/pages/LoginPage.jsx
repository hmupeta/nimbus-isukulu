import { useState } from "react";
import { useNavigate } from "react-router-dom";
import apiClient from "../apiClient";

export default function LoginPage() {
  const [schoolCode, setSchoolCode] = useState(localStorage.getItem("schoolCode") || "school-a");
  const [email, setEmail] = useState(localStorage.getItem("lastEmail") || "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await apiClient.post("/auth/login", { email, password }, { headers: { "X-Tenant-Slug": schoolCode.trim() } });
      localStorage.setItem("token", res.data.token);
      localStorage.setItem("schoolCode", schoolCode.trim());
      localStorage.setItem("lastEmail", email);
      navigate("/");
    } catch (err) {
      setError(err.response?.status === 429 ? "Too many attempts. Please wait a minute and try again."
        : err.response?.data?.error || "Could not sign in. Is the server running?");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-stack">
      <form className="card login-card" onSubmit={submit}>
        <h2 className="login-title">Sign in</h2>
        <p className="muted">Sign in to your school</p>
        <label className="field"><span>School code</span>
          <input value={schoolCode} onChange={(e) => setSchoolCode(e.target.value)} /></label>
        <label className="field"><span>Email</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label className="field"><span>Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <a className="login-back" href="/welcome">← Back to the Nimbus iSukulu website</a>
      </div>
    </div>
  );
}
