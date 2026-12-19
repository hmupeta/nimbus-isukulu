
-- V4__academics.sql
-- Assignments, results, gradebook, and a teacher -> approver workflow.
-- Same RLS pattern as all prior migrations applies to every table below.

CREATE TABLE subjects (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id  uuid NOT NULL REFERENCES tenants(id),
    name       varchar(100) NOT NULL,   -- 'Mathematics', 'English'
    code       varchar(20)  NOT NULL,
    UNIQUE (tenant_id, code)
);

-- Which teacher teaches which subject to which class, for a given term.
CREATE TABLE class_subject_teachers (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id  uuid NOT NULL REFERENCES tenants(id),
    class_id   uuid NOT NULL REFERENCES classes(id),
    subject_id uuid NOT NULL REFERENCES subjects(id),
    teacher_id uuid NOT NULL REFERENCES users(id),
    term_id    uuid NOT NULL REFERENCES terms(id),
    UNIQUE (tenant_id, class_id, subject_id, term_id)
);

CREATE TABLE assignments (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants(id),
    class_id    uuid NOT NULL REFERENCES classes(id),
    subject_id  uuid NOT NULL REFERENCES subjects(id),
    term_id     uuid NOT NULL REFERENCES terms(id),
    created_by  uuid NOT NULL REFERENCES users(id),  -- the teacher
    title       varchar(200) NOT NULL,
    description text,
    max_score   numeric(6,2) NOT NULL,
    weight_pct  numeric(5,2),             -- how much this counts toward the term grade
    due_date    date,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_assignments_tenant_class ON assignments(tenant_id, class_id, term_id);

CREATE TABLE assignment_scores (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id     uuid NOT NULL REFERENCES tenants(id),
    assignment_id uuid NOT NULL REFERENCES assignments(id),
    student_id    uuid NOT NULL REFERENCES students(id),
    score         numeric(6,2),
    comment       varchar(255),
    graded_by     uuid REFERENCES users(id),
    graded_at     timestamptz,
    UNIQUE (tenant_id, assignment_id, student_id)
);

-- One row per student, per subject, per term: the end-of-term result that
-- actually goes into the gradebook/report card. This is distinct from
-- individual assignment_scores above, which just feed into it.
CREATE TABLE subject_results (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id    uuid NOT NULL REFERENCES tenants(id),
    student_id   uuid NOT NULL REFERENCES students(id),
    subject_id   uuid NOT NULL REFERENCES subjects(id),
    term_id      uuid NOT NULL REFERENCES terms(id),
    class_id     uuid NOT NULL REFERENCES classes(id),
    score        numeric(6,2) NOT NULL,
    grade_letter varchar(5),              -- 'A', 'B+'... computed or entered
    teacher_comment varchar(500),
    status       varchar(30) NOT NULL DEFAULT 'DRAFT',
                 -- Three-stage secondary school flow:
                 -- DRAFT -> SUBMITTED_TO_CLASS_TEACHER -> COMPILED
                 --       -> APPROVED  (released to parents)
                 -- Either review stage can send it back to
                 -- RETURNED_BY_CLASS_TEACHER or RETURNED_BY_HEADMASTER,
                 -- which the subject teacher edits and resubmits from.
    entered_by   uuid NOT NULL REFERENCES users(id),      -- the subject teacher
    submitted_at timestamptz,
    compiled_by  uuid REFERENCES users(id),               -- the class teacher
    compiled_at  timestamptz,
    approved_by  uuid REFERENCES users(id),               -- the headmaster
    approved_at  timestamptz,
    rejection_reason varchar(500),
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, student_id, subject_id, term_id)
);
CREATE INDEX idx_subject_results_tenant_status ON subject_results(tenant_id, status);
CREATE INDEX idx_subject_results_tenant_class  ON subject_results(tenant_id, class_id, term_id);

-- Audit trail of every status change, so "who approved/rejected what and when"
-- is never just the latest row on subject_results.
CREATE TABLE subject_result_audit (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants(id),
    subject_result_id uuid NOT NULL REFERENCES subject_results(id),
    from_status varchar(30),
    to_status   varchar(30) NOT NULL,
    actor_id    uuid NOT NULL REFERENCES users(id),
    note        varchar(500),
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Final report card is a view/rollup over subject_results where status = 'APPROVED'
-- for a given student + term — deliberately not its own editable table, so
-- parents can never see a number that hasn't passed review.

GRANT SELECT, INSERT, UPDATE, DELETE ON
    subjects, class_subject_teachers, assignments, assignment_scores,
    subject_results, subject_result_audit
    TO school_app;
