
-- V5__payroll.sql
-- Payroll for school staff (teachers + non-teaching staff). Statutory
-- calculation logic (PAYE bands, NAPSA, NHIMA) is shared with the AfriHR
-- platform's payroll engine rather than re-implemented here - this schema
-- only models what's specific to running payroll inside the school ERP:
-- who the employees are, their pay structure, and the resulting payslips.
-- Every table carries tenant_id and the same RLS policy as earlier modules.

CREATE TABLE employees (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    user_id         uuid REFERENCES users(id),        -- link to login, if they have one
    staff_no        varchar(30) NOT NULL,
    first_name      varchar(100) NOT NULL,
    last_name       varchar(100) NOT NULL,
    role            varchar(30) NOT NULL,              -- TEACHER, CLASS_TEACHER, HEADMASTER, ADMIN, SUPPORT
    employment_type varchar(20) NOT NULL DEFAULT 'FULL_TIME',
    basic_salary    numeric(14,2) NOT NULL,
    currency        varchar(3) NOT NULL DEFAULT 'ZMW',
    bank_name       varchar(100),
    bank_account_no varchar(50),
    napsa_no        varchar(30),
    nhima_no        varchar(30),
    tpin            varchar(30),                       -- ZRA Taxpayer ID Number
    start_date      date NOT NULL,
    end_date        date,
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, staff_no)
);
ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE employees FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON employees
    USING (tenant_id = current_tenant_id())
    WITH CHECK (tenant_id = current_tenant_id());

-- Recurring allowances/deductions per employee (housing, transport, loan repayment, etc.)
CREATE TABLE employee_pay_components (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    employee_id     uuid NOT NULL REFERENCES employees(id),
    component_type  varchar(20) NOT NULL,              -- ALLOWANCE or DEDUCTION
    name            varchar(100) NOT NULL,              -- 'Housing allowance', 'Staff loan repayment'
    amount          numeric(14,2) NOT NULL,
    taxable         boolean NOT NULL DEFAULT true,
    active          boolean NOT NULL DEFAULT true
);
ALTER TABLE employee_pay_components ENABLE ROW LEVEL SECURITY;
ALTER TABLE employee_pay_components FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON employee_pay_components
    USING (tenant_id = current_tenant_id())
    WITH CHECK (tenant_id = current_tenant_id());

-- One per school per month - groups all payslips for a pay run.
CREATE TABLE payroll_runs (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    period_month    int NOT NULL,                      -- 1-12
    period_year     int NOT NULL,
    status          varchar(20) NOT NULL DEFAULT 'DRAFT', -- DRAFT -> APPROVED -> PAID
    run_by          uuid REFERENCES users(id),
    approved_by     uuid REFERENCES users(id),
    approved_at     timestamptz,
    paid_at         timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, period_month, period_year)
);
ALTER TABLE payroll_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE payroll_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON payroll_runs
    USING (tenant_id = current_tenant_id())
    WITH CHECK (tenant_id = current_tenant_id());

-- One per employee per payroll run - the actual computed payslip.
CREATE TABLE payslips (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id),
    payroll_run_id  uuid NOT NULL REFERENCES payroll_runs(id),
    employee_id     uuid NOT NULL REFERENCES employees(id),
    basic_salary    numeric(14,2) NOT NULL,
    gross_pay       numeric(14,2) NOT NULL,    -- basic + taxable allowances
    paye_tax        numeric(14,2) NOT NULL,    -- from AfriHR engine (ZRA bands)
    napsa_employee  numeric(14,2) NOT NULL,
    napsa_employer  numeric(14,2) NOT NULL,    -- not deducted from pay, logged for statutory filing
    nhima_employee  numeric(14,2) NOT NULL,
    nhima_employer  numeric(14,2) NOT NULL,
    other_deductions numeric(14,2) NOT NULL DEFAULT 0,
    net_pay         numeric(14,2) NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (payroll_run_id, employee_id)
);
ALTER TABLE payslips ENABLE ROW LEVEL SECURITY;
ALTER TABLE payslips FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON payslips
    USING (tenant_id = current_tenant_id())
    WITH CHECK (tenant_id = current_tenant_id());
