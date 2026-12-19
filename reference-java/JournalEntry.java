
package com.schoolerp.ledger;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Posts double-entry journal entries. This is the ONLY way invoices and
 * payments should touch the ledger — never insert journal rows by hand
 * elsewhere, or the "debits == credits" invariant can drift.
 */
@Entity
@Table(name = "journal_entries")
public class JournalEntry {

    @Id
    @GeneratedValue
    private UUID id;

    private LocalDate entryDate;
    private String description;
    private String sourceType; // INVOICE, PAYMENT, REVERSAL
    private UUID sourceId;

    @OneToMany(mappedBy = "journalEntry", cascade = CascadeType.ALL)
    private List<JournalLine> lines = new ArrayList<>();

    public void addLine(UUID accountId, BigDecimal debit, BigDecimal credit) {
        JournalLine line = new JournalLine();
        line.setJournalEntry(this);
        line.setAccountId(accountId);
        line.setDebit(debit);
        line.setCredit(credit);
        lines.add(line);
    }

    /** Call before persisting. Throws if the entry doesn't balance. */
    public void validateBalanced() {
        BigDecimal totalDebit = lines.stream().map(JournalLine::getDebit)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal totalCredit = lines.stream().map(JournalLine::getCredit)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        if (totalDebit.compareTo(totalCredit) != 0) {
            throw new IllegalStateException(
                "Unbalanced journal entry: debit=" + totalDebit + " credit=" + totalCredit);
        }
    }

    // getters / setters omitted for brevity
    public UUID getId() { return id; }
    public List<JournalLine> getLines() { return lines; }
    public void setEntryDate(LocalDate d) { this.entryDate = d; }
    public void setDescription(String d) { this.description = d; }
    public void setSourceType(String t) { this.sourceType = t; }
    public void setSourceId(UUID id) { this.sourceId = id; }
}
