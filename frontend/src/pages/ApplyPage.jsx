import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import apiClient from "../apiClient";
import { ErrorBox } from "../components/ui";
import { errorText } from "../format";

/** The public application form. No login. Each school has its own address: /apply/<school-code>. */
export default function ApplyPage() {
  const { slug } = useParams();
  const [classes, setClasses] = useState([]);
  const [f, setF] = useState({ first_name: "", last_name: "", date_of_birth: "", gender: "", applying_for_class_id: "", previous_school: "", guardian_first_name: "", guardian_last_name: "", guardian_phone: "", guardian_email: "", guardian_relationship: "Parent" });
  const [done, setDone] = useState(null);
  const [error, setError] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  useEffect(() => { apiClient.get(`/public/admissions/${slug}/classes`).then((r) => setClasses(r.data)).catch(() => {}); }, [slug]);
  async function submit(e) {
    e.preventDefault(); setError("");
    try { const r = await apiClient.post(`/public/admissions/${slug}/apply`, f); setDone(r.data); }
    catch (err) { setError(errorText(err)); }
  }
  if (done) return <div className="login-wrap"><div className="card login-card"><h2>Application received</h2><p>{done.message}</p><p>Your application number: <strong>{done.applicationNo}</strong></p></div></div>;
  return (
    <div className="login-wrap" style={{ alignItems: "start", padding: 24 }}>
      <form className="card form" onSubmit={submit} style={{ width: "100%", maxWidth: 560 }}>
        <h2>Apply for a place</h2>
        <ErrorBox message={error} />
        <div className="filters"><label className="field required"><span>Child's first name</span><input value={f.first_name} onChange={set("first_name")} required /></label>
          <label className="field required"><span>Child's surname</span><input value={f.last_name} onChange={set("last_name")} required /></label></div>
        <div className="filters"><label className="field"><span>Date of birth</span><input type="date" value={f.date_of_birth} onChange={set("date_of_birth")} /></label>
          <label className="field"><span>Gender</span><select value={f.gender} onChange={set("gender")}><option value="">—</option><option>Female</option><option>Male</option></select></label></div>
        <label className="field"><span>Applying for</span><select value={f.applying_for_class_id} onChange={set("applying_for_class_id")}><option value="">Not sure yet</option>{classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label className="field"><span>Previous school</span><input value={f.previous_school} onChange={set("previous_school")} /></label>
        <h3>Parent or guardian</h3>
        <div className="filters"><label className="field required"><span>First name</span><input value={f.guardian_first_name} onChange={set("guardian_first_name")} required /></label>
          <label className="field required"><span>Surname</span><input value={f.guardian_last_name} onChange={set("guardian_last_name")} required /></label></div>
        <div className="filters"><label className="field"><span>Phone</span><input value={f.guardian_phone} onChange={set("guardian_phone")} /></label>
          <label className="field"><span>Email</span><input type="email" value={f.guardian_email} onChange={set("guardian_email")} /></label></div>
        <small className="muted">Give a phone number or an email so the school can reach you.</small>
        <div className="form-actions"><button className="primary">Send application</button></div>
      </form>
    </div>
  );
}
