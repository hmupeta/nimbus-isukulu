
package com.schoolerp.payroll;

import java.math.BigDecimal;

/**
 * Thin interface over the statutory calculation engine. The school ERP does
 * not reimplement ZRA PAYE bands, NAPSA, or NHIMA rates - it calls the same
 * engine as the AfriHR platform, either as a shared library dependency or
 * as a small internal HTTP service, whichever AfriHR exposes it as.
 */
public interface StatutoryCalculator {
    StatutoryResult calculate(BigDecimal taxableIncome, BigDecimal basicSalary);
}

/** result record - mirrors AfriHR's payroll engine output fields */
record StatutoryResult(
        BigDecimal payeTax,
        BigDecimal napsaEmployee,
        BigDecimal napsaEmployer,
        BigDecimal nhimaEmployee,
        BigDecimal nhimaEmployer
) {}
