
package com.schoolerp.messaging;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

/**
 * Builds the message content and decides WHO to notify (the primary
 * guardian on the invoice's student) then hands off to WhatsAppClient.
 * Keeping this separate from WhatsAppClient means swapping providers
 * later (e.g. a BSP like Twilio or 360dialog) only touches the client.
 */
@Service
public class WhatsAppNotifier {

    private final WhatsAppClient whatsAppClient;
    private final TenantWhatsAppConfigRepository configRepository; // per-tenant phone_number_id + token
    private final GuardianLookupService guardianLookupService;     // resolves primary guardian + phone

    public WhatsAppNotifier(WhatsAppClient whatsAppClient,
                             TenantWhatsAppConfigRepository configRepository,
                             GuardianLookupService guardianLookupService) {
        this.whatsAppClient = whatsAppClient;
        this.configRepository = configRepository;
        this.guardianLookupService = guardianLookupService;
    }

    public void sendInvoiceIssued(UUID tenantId, UUID invoiceId, UUID studentId,
                                   String studentName, String className,
                                   BigDecimal amount, LocalDate dueDate) {
        var config = configRepository.getForTenant(tenantId);
        var guardian = guardianLookupService.findPrimaryGuardian(studentId);

        whatsAppClient.sendTemplate(
                config.phoneNumberId(),
                config.accessToken(),
                guardian.phoneE164(),
                "invoice_notice",     // must match a template approved in WhatsApp Manager
                "en",
                List.of(studentName, className, amount.toPlainString(), dueDate.toString())
        );
    }

    public void sendReceiptConfirmation(UUID invoiceId, UUID paymentId) {
        // Same pattern: look up invoice -> student -> primary guardian,
        // then send the "payment_receipt" template with amount + date paid.
        // Left as a stub to keep this example focused.
    }

    public void sendOverdueReminder(UUID invoiceId) {
        // Same pattern again, using an "overdue_reminder" template.
        // Consider throttling these (e.g. once every 3-4 days) to avoid
        // messaging fatigue and template-quality downgrades from Meta.
    }
}
