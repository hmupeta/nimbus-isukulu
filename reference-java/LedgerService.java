
package com.schoolerp.ledger;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Example of how invoice issuance and payment receipt each post exactly
 * one balanced journal entry. Account IDs below would come from each
 * tenant's chart_of_accounts (looked up by code, e.g. "1100" = Accounts
 * Receivable, "4000" = Tuition Revenue, "1000" = Cash).
 */
@Service
public class LedgerService {

    private final JournalEntryRepository journalEntryRepository;

    public LedgerService(JournalEntryRepository journalEntryRepository) {
        this.journalEntryRepository = journalEntryRepository;
    }

    @Transactional
    public JournalEntry postInvoiceIssued(UUID invoiceId, BigDecimal amount,
                                           UUID receivableAccountId, UUID revenueAccountId) {
        JournalEntry entry = new JournalEntry();
        entry.setEntryDate(LocalDate.now());
        entry.setDescription("Invoice issued");
        entry.setSourceType("INVOICE");
        entry.setSourceId(invoiceId);

        entry.addLine(receivableAccountId, amount, BigDecimal.ZERO);   // debit AR
        entry.addLine(revenueAccountId, BigDecimal.ZERO, amount);      // credit revenue

        entry.validateBalanced();
        return journalEntryRepository.save(entry);
    }

    @Transactional
    public JournalEntry postPaymentReceived(UUID paymentId, BigDecimal amount,
                                             UUID cashAccountId, UUID receivableAccountId) {
        JournalEntry entry = new JournalEntry();
        entry.setEntryDate(LocalDate.now());
        entry.setDescription("Payment received");
        entry.setSourceType("PAYMENT");
        entry.setSourceId(paymentId);

        entry.addLine(cashAccountId, amount, BigDecimal.ZERO);         // debit cash
        entry.addLine(receivableAccountId, BigDecimal.ZERO, amount);   // credit AR

        entry.validateBalanced();
        return journalEntryRepository.save(entry);
    }

    /** Reversal: same accounts, swapped sides. Never edit or delete the original. */
    @Transactional
    public JournalEntry reverse(JournalEntry original) {
        JournalEntry reversal = new JournalEntry();
        reversal.setEntryDate(LocalDate.now());
        reversal.setDescription("Reversal of " + original.getId());
        reversal.setSourceType("REVERSAL");
        reversal.setSourceId(original.getId());

        original.getLines().forEach(line ->
            reversal.addLine(line.getAccountId(), line.getCredit(), line.getDebit()));

        reversal.validateBalanced();
        return journalEntryRepository.save(reversal);
    }
}
