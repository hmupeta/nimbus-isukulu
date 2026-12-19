import { useState } from "react";
import apiClient from "../apiClient";
import ResourcePage from "../components/ResourcePage";
import Icon, { ActionButton, IconAction } from "../components/Icon";

import { Badge, Modal } from "../components/ui";
import { fmtDate, money, ROLE_LABELS } from "../format";

const yesNo = (v) => (v ? "Yes" : "No");
const person = (x) => `${x.firstName} ${x.lastName}`;

export const Students = ({ me }) => (
  <ResourcePage title="Students" subtitle={me.role === "TEACHER" ? "Students in the classes you lead or teach." : undefined}
    endpoint="/students" itemName="student" canEdit={me.role === "ADMIN"} searchable
    filters={[{ param: "classId", label: "All classes", optionsFrom: "/classes" }]}
    columns={[
      { label: "Admission no.", key: "admissionNo" },
      { label: "Name", render: person },
      { label: "Class", key: "className" },
      { label: "Status", render: (r) => <Badge status={r.status} /> },
    ]}
    fields={[
      { name: "admissionNo", label: "Admission number", required: true },
      { name: "firstName", label: "First name", required: true },
      { name: "lastName", label: "Last name", required: true },
      { name: "gender", label: "Gender", type: "select", options: [{ value: "Female", label: "Female" }, { value: "Male", label: "Male" }] },
      { name: "dateOfBirth", label: "Date of birth", type: "date" },
      { name: "schoolClass", label: "Class", type: "select", optionsFrom: "/classes" },
      { name: "status", label: "Status", type: "select", required: true, default: "ACTIVE",
        options: ["ACTIVE", "GRADUATED", "TRANSFERRED", "WITHDRAWN"].map((v) => ({ value: v, label: v[0] + v.slice(1).toLowerCase() })) },
    ]} />
);

export const Classes = ({ me }) => (
  <ResourcePage title={me.role === "TEACHER" ? "My classes" : "Classes"} endpoint="/classes" itemName="class"
    canEdit={me.role === "ADMIN"} searchable
    columns={[
      { label: "Class", key: "name" }, { label: "Grade", key: "gradeLevelName" }, { label: "Year", key: "academicYearName" },
      { label: "Class teacher", render: (r) => r.classTeacherName || "— not set —" }, { label: "Students", key: "studentCount" },
    ]}
    fields={[
      { name: "name", label: "Class name", required: true, help: "For example 8A" },
      { name: "gradeLevel", label: "Grade level", type: "select", required: true, optionsFrom: "/grade-levels" },
      { name: "academicYear", label: "Academic year", type: "select", required: true, optionsFrom: "/academic-years" },
      { name: "classTeacher", label: "Class teacher", type: "select", optionsFrom: "/users", optionsParams: { role: "TEACHER" }, optionLabel: (u) => u.fullName },
    ]} />
);

export const Years = () => (
  <ResourcePage title="Academic years" endpoint="/academic-years" itemName="academic year" canEdit
    columns={[{ label: "Year", key: "name" }, { label: "Starts", render: (r) => fmtDate(r.startDate) },
      { label: "Ends", render: (r) => fmtDate(r.endDate) }, { label: "Current", render: (r) => yesNo(r.isCurrent) }]}
    fields={[{ name: "name", label: "Name", required: true, help: "For example 2026" },
      { name: "startDate", label: "Start date", type: "date", required: true }, { name: "endDate", label: "End date", type: "date", required: true },
      { name: "isCurrent", label: "This is the current year", type: "checkbox" }]} />
);

export const Terms = () => (
  <ResourcePage title="Terms" subtitle="Mark exactly one term as current. Results and invoices default to it." endpoint="/terms" itemName="term" canEdit
    columns={[{ label: "Term", key: "name" }, { label: "Year", key: "academicYearName" }, { label: "Starts", render: (r) => fmtDate(r.startDate) },
      { label: "Ends", render: (r) => fmtDate(r.endDate) }, { label: "Current", render: (r) => yesNo(r.isCurrent) }]}
    fields={[{ name: "academicYear", label: "Academic year", type: "select", required: true, optionsFrom: "/academic-years" },
      { name: "name", label: "Name", required: true, help: "For example Term 1" },
      { name: "startDate", label: "Start date", type: "date", required: true }, { name: "endDate", label: "End date", type: "date", required: true },
      { name: "isCurrent", label: "This is the current term", type: "checkbox" }]} />
);

export const Grades = () => (
  <ResourcePage title="Grade levels" endpoint="/grade-levels" itemName="grade level" canEdit
    columns={[{ label: "Grade level", key: "name" }, { label: "Order", key: "sortOrder" }]}
    fields={[{ name: "name", label: "Name", required: true, help: "For example Grade 8" },
      { name: "sortOrder", label: "Order", type: "number", default: 0 }]} />
);

export const Subjects = ({ me }) => (
  <ResourcePage title="Subjects" endpoint="/subjects" itemName="subject" canEdit={me.role === "ADMIN"} searchable
    columns={[{ label: "Subject", key: "name" }, { label: "Code", key: "code" }]}
    fields={[{ name: "name", label: "Name", required: true }, { name: "code", label: "Code" }]} />
);

export const Allocations = () => (
  <ResourcePage title="Subject teachers" subtitle="Who teaches which subject in which class. Only that teacher can enter its results."
    endpoint="/allocations" itemName="assignment" canEdit
    filters={[{ param: "classId", label: "All classes", optionsFrom: "/classes" }]}
    columns={[{ label: "Class", key: "className" }, { label: "Subject", key: "subjectName" }, { label: "Teacher", key: "teacherName" }]}
    fields={[{ name: "schoolClass", label: "Class", type: "select", required: true, optionsFrom: "/classes" },
      { name: "subject", label: "Subject", type: "select", required: true, optionsFrom: "/subjects" },
      { name: "teacher", label: "Teacher", type: "select", required: true, optionsFrom: "/users", optionsParams: { role: "TEACHER" }, optionLabel: (u) => u.fullName }]} />
);

export const Grading = () => (
  <ResourcePage title="Grading scale" subtitle="A score gets the grade with the highest minimum score it reaches. Use letters or numbers."
    endpoint="/grade-scale" itemName="grade" canEdit
    columns={[{ label: "Grade", key: "grade" }, { label: "Minimum score", key: "minScore" }, { label: "Remark", key: "remark" }]}
    fields={[{ name: "grade", label: "Grade", required: true }, { name: "minScore", label: "Minimum score", type: "number", required: true },
      { name: "remark", label: "Remark" }]} />
);

export const Users = () => (
  <ResourcePage title="Staff & users" subtitle="Create accounts for teachers, the headmaster, the bursar and parents. New accounts must choose their own password at first login." endpoint="/users" itemName="user" canEdit searchable
    rowActions={[{ label: "Reset password", run: async (row) => {
      if (!window.confirm(`Reset the password for ${row.fullName}? Their current password will stop working.`)) return "";
      const r = await apiClient.post(`/users/${row.id}/reset-password`);
      return `Temporary password for ${row.fullName}: ${r.data.temporaryPassword}. Give it to them now. It is not shown again, and they must change it at their next login.`;
    } }]}
    columns={[{ label: "Name", key: "fullName" }, { label: "Email", key: "email" }, { label: "Role", render: (r) => ROLE_LABELS[r.role] },
      { label: "Active", render: (r) => yesNo(r.isEnabled) }]}
    fields={[{ name: "fullName", label: "Full name", required: true }, { name: "email", label: "Email", type: "email", required: true },
      { name: "role", label: "Role", type: "select", required: true, options: Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label })) },
      { name: "password", label: "Password", type: "password", required: true, help: "At least 8 characters" },
      { name: "isEnabled", label: "Account is active", type: "checkbox", default: true }]} />
);

export const Guardians = () => (
  <ResourcePage title="Guardians" subtitle="Link a guardian to a parent login so they can see their children." endpoint="/guardians" itemName="guardian" canEdit searchable
    columns={[{ label: "Name", render: person }, { label: "Phone", key: "phone" }, { label: "WhatsApp number", key: "whatsappNumber" }, { label: "WhatsApp messages", render: (r) => (r.whatsappOptOut ? "Opted out" : "On") }, { label: "Parent login", key: "userEmail" }]}
    fields={[{ name: "firstName", label: "First name", required: true }, { name: "lastName", label: "Last name", required: true },
      { name: "phone", label: "Phone" }, { name: "whatsappNumber", label: "WhatsApp number", help: "If blank, the phone number is used" }, { name: "email", label: "Email", type: "email" },
      { name: "whatsappOptOut", label: "This parent asked NOT to receive WhatsApp messages", type: "checkbox" },
      { name: "user", label: "Parent login", type: "select", optionsFrom: "/users", optionsParams: { role: "PARENT" }, optionLabel: (u) => `${u.fullName} (${u.email})` }]} />
);

export const FamilyLinks = () => (
  <ResourcePage title="Family links" subtitle="Which guardian is responsible for which student." endpoint="/student-guardians" itemName="link" canEdit
    columns={[{ label: "Student", key: "studentName" }, { label: "Guardian", key: "guardianName" }, { label: "Relationship", key: "relationship" },
      { label: "Primary contact", render: (r) => yesNo(r.isPrimary) }]}
    fields={[{ name: "student", label: "Student", type: "select", required: true, optionsFrom: "/students", optionLabel: (s) => `${s.firstName} ${s.lastName} (${s.admissionNo})` },
      { name: "guardian", label: "Guardian", type: "select", required: true, optionsFrom: "/guardians", optionLabel: person },
      { name: "relationship", label: "Relationship" }, { name: "isPrimary", label: "Primary contact (billing)", type: "checkbox" }]} />
);


/** The details of one fee: its type, amount, and for optional fees, which students have opted in. */
function ShowFeeDetails({ item, currency }) {
  const [open, setOpen] = useState(false);
  const [students, setStudents] = useState(null);
  const optional = item.kind === "OPTIONAL";
  const openNow = () => {
    setOpen(true);
    if (optional) apiClient.get("/fees/opt-in-students", { params: { fee_item_id: item.id } })
      .then((x) => setStudents(x.data.students.filter((s) => s.optedIn))).catch(() => setStudents([]));
  };
  return (
    <>
      <ActionButton icon="eye" label="Show" onClick={openNow} />
      {open && (
        <Modal title={item.name} onClose={() => setOpen(false)}>
          <div className="stats">
            <div className="stat"><div className="stat-label">Type</div><div className="stat-value">{optional ? "Optional (opt-in)" : "Mandatory (everyone)"}</div></div>
            <div className="stat"><div className="stat-label">Amount</div><div className="stat-value">{money(item.amount, currency)}</div></div>
            <div className="stat"><div className="stat-label">Term</div><div className="stat-value">{item.termName}</div></div>
            <div className="stat"><div className="stat-label">Grade</div><div className="stat-value">{item.gradeLevelName || "All grades"}</div></div>
          </div>
          {optional ? (
            <>
              <h3>Opted in ({students ? students.length : "…"})</h3>
              {students && students.length === 0 && <p className="muted">No student has opted in yet. Use Optional services to add them.</p>}
              {students && students.length > 0 && <ul className="plain-list">{students.map((s) => <li key={s.studentId}>{s.name} <span className="muted small">{s.className}</span></li>)}</ul>}
            </>
          ) : (
            <p className="muted">Charged to every student on the term invoice. Students cannot opt out of mandatory fees.</p>
          )}
        </Modal>
      )}
    </>
  );
}

export const FeeItems = ({ me }) => (
  <ResourcePage title="Fee items" subtitle="What is charged each term. Leave the grade empty to charge every grade." endpoint="/fee-items" itemName="fee item"
    canEdit={["ADMIN", "FINANCE"].includes(me.role)} searchable
    filters={[{ param: "termId", label: "All terms", optionsFrom: "/terms", optionLabel: (t) => `${t.name} ${t.academicYearName}` },
      { param: "kind", label: "All types", options: [{ value: "MANDATORY", label: "Mandatory" }, { value: "OPTIONAL", label: "Optional" }] }]}
    columns={[{ label: "Item", key: "name" }, { label: "Type", render: (r) => <span className={`chip ${r.kind === "OPTIONAL" ? "chip-info" : "chip-muted"}`}>{r.kind === "OPTIONAL" ? "Optional" : "Mandatory"}</span> },
      { label: "Term", key: "termName" }, { label: "Grade", render: (r) => r.gradeLevelName || "All grades" },
      { label: "Amount", render: (r) => money(r.amount, me.currency) },
      { label: "Details", render: (r) => <ShowFeeDetails item={r} currency={me.currency} /> }]}
    fields={[{ name: "name", label: "Name", required: true, help: "For example Tuition" },
      { name: "amount", label: "Amount", type: "number", required: true },
      { name: "term", label: "Term", type: "select", required: true, optionsFrom: "/terms", optionLabel: (t) => `${t.name} ${t.academicYearName}` },
      { name: "gradeLevel", label: "Grade level", type: "select", optionsFrom: "/grade-levels" },
      { name: "kind", label: "Type", type: "select", required: true, help: "Mandatory fees go on every student's invoice. Optional fees only on the invoices of students who opt in.", options: [{ value: "MANDATORY", label: "Mandatory (every student)" }, { value: "OPTIONAL", label: "Optional (opt-in only)" }] }]} />
);
