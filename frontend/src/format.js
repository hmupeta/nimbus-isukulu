export const ROLE_LABELS = {
  ADMIN: "School admin", HEADMASTER: "Headmaster", TEACHER: "Teacher", FINANCE: "Bursar", PARENT: "Parent",
};

export const STATUS_LABELS = {
  NOT_STARTED: "Not started", DRAFT: "Draft", RETURNED: "Returned for fixes", SUBMITTED: "With class teacher",
  COMPILED: "With headmaster", APPROVED: "Approved", PAID: "Paid", PARTIAL: "Part paid", UNPAID: "Unpaid",
  PENDING: "Waiting", SUCCEEDED: "Paid", EXPIRED: "Timed out",
  QUEUED: "Queued", SENT: "Sent", DELIVERED: "Delivered", READ: "Read", FAILED: "Failed", SKIPPED: "Skipped",
  ACTIVE: "Active", GRADUATED: "Graduated", TRANSFERRED: "Transferred", WITHDRAWN: "Withdrawn",
};

export function money(n, currency = "ZMW") {
  return `${currency} ${Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

const words = (k) => k.replace(/([A-Z])/g, " $1").replace(/^./, (c) => c.toUpperCase());

export function errorText(err) {
  const d = err?.response?.data;
  if (!d) return "Could not reach the server. Is it running?";
  if (typeof d === "string") return "Something went wrong on the server.";
  if (d.detail) return d.detail;
  if (d.error) return d.error;
  return Object.entries(d)
    .map(([k, v]) => `${words(k)}: ${Array.isArray(v) ? v.join(" ") : v}`)
    .join("  ");
}

export const fmtDate = (d) => (d ? new Date(d + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "—");
