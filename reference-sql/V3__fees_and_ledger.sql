
-- V3__fees_and_ledger.sql
-- Double-entry ledger + fees. Same RLS pattern as previous migrations applies
-- to every table below (ENABLE/FORCE row level security, tenant_isolation policy,
-- GRANT to school_app) — omitted here for brevity, not because it's skipped.

CREATE TABLE chart_of_accounts (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id  uuid NOT NULL REFERENCES tenants(id),
    code       varchar(20)  NOT NULL,     -- '1000', '4000'...
    name       varchar(100) NOT NULL,     -- 'Accounts Receivable', 'Tuition Revenue'
    type       varchar(20)  NOT NULL,     -- ASSET, LIABILITY, EQUITY, REVENUE, EXPENSE
    UNIQUE (tenant_id, code)
);

CREATE TABLE journal_entries (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants(id),
    entry_date  date NOT NULL,
    description varchar(255) NOT NULL,
    source_type varchar(30)  NOT NULL,    -- 'INVOICE', 'PAYMENT', 'REVERSAL'
    source_id   uuid,                     -- id of the invoice/payment that caused this
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  uuid REFERENCES users(id)
    -- Never updated or deleted. To undo one, insert a REVERSAL entry.
);

CREATE TABLE journal_lines (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants(id),
    journal_entry_id  uuid NOT NULL REFERENCES journal_entries(id),
    account_id        uuid NOT NULL REFERENCES chart_of_accounts(id),
    debit             numeric(14,2) NOT NULL DEFAULT 0,
    credit            numeric(14,2) NOT NULL DEFAULT 0,
    CHECK (debit >= 0 AND credit >= 0),
    CHECK (debit = 0 OR credit = 0)        -- a line is either a debit or a credit, not both
);
CREATE INDEX idx_journal_lines_entry   ON journal_lines(journal_entry_id);
CREATE INDEX idx_journal_lines_account ON journal_lines(tenant_id, account_id);

-- A trigger (app or DB level) should enforce: for each journal_entry_id,
-- sum(debit) = sum(credit). Do this in a BEFORE COMMIT check / deferred
-- constraint trigger, not just in application code.

CREATE TABLE fee_structures (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    grade_level_id  uuid NOT NULL REFERENCES grade_levels(id),
    academic_year_id uuid NOT NULL REFERENCES academic_years(id),
    name            varchar(100) NOT NULL,  -- 'Grade 8 Tuition 2026'
    amount          numeric(14,2) NOT NULL,
    frequency       varchar(20) NOT NULL,   -- 'PER_TERM', 'ANNUAL', 'ONE_OFF'
    revenue_account_id uuid NOT NULL REFERENCES chart_of_accounts(id),
    UNIQUE (tenant_id, grade_level_id, academic_year_id, name)
);

CREATE TABLE invoices (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants(id),
    student_id  uuid NOT NULL REFERENCES students(id),
    term_id     uuid NOT NULL REFERENCES terms(id),
    invoice_no  varchar(30) NOT NULL,
    issue_date  date NOT NULL DEFAULT current_date,
    due_date    date NOT NULL,
    total_amount numeric(14,2) NOT NULL,
    status      varchar(20) NOT NULL DEFAULT 'OPEN', -- OPEN, PARTIALLY_PAID, PAID, VOID
    journal_entry_id uuid REFERENCES journal_entries(id),
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, invoice_no)
);
CREATE INDEX idx_invoices_tenant_student ON invoices(tenant_id, student_id);
CREATE INDEX idx_invoices_tenant_status  ON invoices(tenant_id, status);

CREATE TABLE invoice_lines (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    invoice_id      uuid NOT NULL REFERENCES invoices(id),
    fee_structure_id uuid NOT NULL REFERENCES fee_structures(id),
    description     varchar(200) NOT NULL,
    amount          numeric(14,2) NOT NULL
);

CREATE TABLE payments (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    invoice_id      uuid NOT NULL REFERENCES invoices(id),
    guardian_id     uuid REFERENCES guardians(id),
    provider        varchar(20) NOT NULL,    -- 'STRIPE', 'PAYPAL', 'MTN_MOMO', 'AIRTEL_MONEY'
    provider_ref    varchar(100) NOT NULL,   -- external transaction id, used for idempotency
    amount          numeric(14,2) NOT NULL,
    currency        char(3) NOT NULL DEFAULT 'ZMW',
    status          varchar(20) NOT NULL,    -- PENDING, SUCCEEDED, FAILED, REVERSED
    journal_entry_id uuid REFERENCES journal_entries(id),
    received_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, provider, provider_ref)  -- the idempotency guard for webhooks
);
CREATE INDEX idx_payments_tenant_invoice ON payments(tenant_id, invoice_id);

GRANT SELECT, INSERT, UPDATE, DELETE ON
    chart_of_accounts, journal_entries, journal_lines,
    fee_structures, invoices, invoice_lines, payments
    TO school_app;
