import { STATUS_LABELS } from "../format";

export function Badge({ status }) {
  return <span className={`badge badge-${String(status).toLowerCase()}`}>{STATUS_LABELS[status] || status}</span>;
}

export function Modal({ title, children, onClose }) {
  return (
    <div className="overlay" role="dialog" aria-label={title}>
      <div className="modal">
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" aria-label="Close" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export const ErrorBox = ({ message }) => (message ? <div className="alert alert-error" role="alert">{message}</div> : null);
export const InfoBox = ({ message, tone = "info" }) => (message ? <div className={`alert alert-${tone}`}>{message}</div> : null);

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      <div className="header-actions">{children}</div>
    </div>
  );
}

export function StatCard({ label, value }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}
