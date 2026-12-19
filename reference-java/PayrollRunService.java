
package com.schoolerp.payroll;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Runs payroll for all active employees in a given month. Statutory
 * calculations (PAYE bands, NAPSA, NHIMA) are delegated to StatutoryCalculator,
 * which wraps the same compliance engine used by the AfriHR platform -
 * we don't reimplement ZRA tax bands here, just call out to it.
 */
@Service
public class PayrollRunService {

    private final EmployeeRepository employeeRepository;
    private final EmployeePayComponentRepository payComponentRepository;
    private final PayrollRunRepository payrollRunRepository;
    private final PayslipRepository payslipRepository;
    private final StatutoryCalculator statutoryCalculator; // shared engine, see interface below
    private final LedgerService ledgerService;             // same double-entry ledger as fees

    public PayrollRunService(EmployeeRepository employeeRepository,
                              EmployeePayComponentRepository payComponentRepository,
                              PayrollRunRepository payrollRunRepository,
                              PayslipRepository payslipRepository,
                              StatutoryCalculator statutoryCalculator,
                              LedgerService ledgerService) {
        this.employeeRepository = employeeRepository;
        this.payComponentRepository = payComponentRepository;
        this.payrollRunRepository = payrollRunRepository;
        this.payslipRepository = payslipRepository;
        this.statutoryCalculator = statutoryCalculator;
        this.ledgerService = ledgerService;
    }

    @Transactional
    public PayrollRun createDraftRun(int month, int year, UUID runByUserId) {
        PayrollRun run = new PayrollRun();
        run.setPeriodMonth(month);
        run.setPeriodYear(year);
        run.setStatus(PayrollRunStatus.DRAFT);
        run.setRunBy(runByUserId);
        run = payrollRunRepository.save(run);

        List<Employee> activeEmployees = employeeRepository.findActive();
        for (Employee employee : activeEmployees) {
            payslipRepository.save(computePayslip(run, employee));
        }
        return run;
    }

    private Payslip computePayslip(PayrollRun run, Employee employee) {
        List<EmployeePayComponent> components = payComponentRepository.findActiveByEmployee(employee.getId());

        BigDecimal taxableAllowances = sumByType(components, "ALLOWANCE", true);
        BigDecimal nonTaxableAllowances = sumByType(components, "ALLOWANCE", false);
        BigDecimal otherDeductions = sumByType(components, "DEDUCTION", null);

        BigDecimal grossPay = employee.getBasicSalary()
                .add(taxableAllowances)
                .add(nonTaxableAllowances);

        BigDecimal taxableIncome = employee.getBasicSalary().add(taxableAllowances);

        // Delegates to the same statutory engine AfriHR uses - ZRA PAYE bands, NAPSA, NHIMA.
        StatutoryResult statutory = statutoryCalculator.calculate(taxableIncome, employee.getBasicSalary());

        BigDecimal netPay = grossPay
                .subtract(statutory.payeTax())
                .subtract(statutory.napsaEmployee())
                .subtract(statutory.nhimaEmployee())
                .subtract(otherDeductions);

        Payslip payslip = new Payslip();
        payslip.setPayrollRun(run);
        payslip.setEmployee(employee);
        payslip.setBasicSalary(employee.getBasicSalary());
        payslip.setGrossPay(grossPay);
        payslip.setPayeTax(statutory.payeTax());
        payslip.setNapsaEmployee(statutory.napsaEmployee());
        payslip.setNapsaEmployer(statutory.napsaEmployer());
        payslip.setNhimaEmployee(statutory.nhimaEmployee());
        payslip.setNhimaEmployer(statutory.nhimaEmployer());
        payslip.setOtherDeductions(otherDeductions);
        payslip.setNetPay(netPay);
        return payslip;
    }

    private BigDecimal sumByType(List<EmployeePayComponent> components, String type, Boolean taxable) {
        return components.stream()
                .filter(c -> c.getComponentType().equals(type))
                .filter(c -> taxable == null || c.isTaxable() == taxable)
                .map(EmployeePayComponent::getAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    /** Headmaster/finance admin approves the run - locks it from further edits. */
    @Transactional
    public void approve(UUID payrollRunId, UUID approverId) {
        PayrollRun run = payrollRunRepository.getById(payrollRunId);
        run.setStatus(PayrollRunStatus.APPROVED);
        run.setApprovedBy(approverId);
        payrollRunRepository.save(run);
    }

    /** Marks the run paid and posts the whole run to the ledger as one journal entry per payslip. */
    @Transactional
    public void markPaid(UUID payrollRunId) {
        PayrollRun run = payrollRunRepository.getById(payrollRunId);
        if (run.getStatus() != PayrollRunStatus.APPROVED) {
            throw new IllegalStateException("Payroll run must be approved before it can be marked paid");
        }
        List<Payslip> payslips = payslipRepository.findByPayrollRun(payrollRunId);
        for (Payslip p : payslips) {
            ledgerService.postPayrollDisbursement(p); // debits salary expense, credits bank + statutory payables
        }
        run.setStatus(PayrollRunStatus.PAID);
        payrollRunRepository.save(run);
    }

    public enum PayrollRunStatus { DRAFT, APPROVED, PAID }
}
