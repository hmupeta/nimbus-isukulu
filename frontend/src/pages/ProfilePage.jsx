import { PageHeader } from "../components/ui";
import { ROLE_LABELS } from "../format";
import Icon from "../components/Icon";

/** My profile: who you are signed in as, and what you are assigned to. */
export default function ProfilePage({ me, onChangePassword }) {
  return (
    <div className="page">
      <PageHeader title="My profile" subtitle="Your account and what you are assigned to." />
      <div className="card profile-card">
        <div className="profile-head">
          <span className="user-avatar xl">{(me.fullName || "U").charAt(0).toUpperCase()}</span>
          <div>
            <h2 style={{ margin: 0 }}>{me.fullName}</h2>
            <div className="muted">{ROLE_LABELS[me.role]} · {me.schoolName}</div>
          </div>
        </div>
        {me.classTeacherOf?.length > 0 && <p><strong>Class teacher of:</strong> {me.classTeacherOf.map((c) => c.name).join(", ")}</p>}
        {me.teaching?.length > 0 && (
          <p><strong>Teaching:</strong> {me.teaching.map((t) => `${t.subjectName} (${t.className})`).join(", ")}</p>
        )}
        <div className="form-actions" style={{ justifyContent: "flex-start" }}>
          <button className="primary" onClick={onChangePassword}><Icon name="key" size={16} /> Change password</button>
        </div>
      </div>
    </div>
  );
}
