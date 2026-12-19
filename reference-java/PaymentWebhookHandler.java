
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Shared entry point for ALL provider webhooks (Stripe, PayPal, MTN MoMo,
 * Airtel Money). Each provider-specific controller verifies its own
 * signature, maps its payload to these plain fields, then calls this.
 *
 * Idempotency relies on the UNIQUE (tenant_id, provider, provider_ref)
 * constraint on payments — mobile money callbacks can arrive late or
 * twice, so this must be safe to call more than once with the same ref.
 */
@Service
public class PaymentWebhookHandler {

    private final PaymentRepository paymentRepository;
    private final InvoiceService invoiceService;
    private final LedgerPostingService ledgerPostingService; // wraps LedgerService + account lookup
    private final WhatsAppNotifier whatsAppNotifier;

    public PaymentWebhookHandler(PaymentRepository paymentRepository,
                                  InvoiceService invoiceService,
                                  LedgerPostingService ledgerPostingService,
                                  WhatsAppNotifier whatsAppNotifier) {
        this.paymentRepository = paymentRepository;
        this.invoiceService = invoiceService;
        this.ledgerPostingService = ledgerPostingService;
        this.whatsAppNotifier = whatsAppNotifier;
    }

    @Transactional
    public void handleSuccessfulPayment(UUID tenantId, String provider, String providerRef,
                                         UUID invoiceId, BigDecimal amount, String currency) {

        boolean alreadyProcessed = paymentRepository
                .existsByTenantIdAndProviderAndProviderRef(tenantId, provider, providerRef);
        if (alreadyProcessed) {
            return; // webhook replay — nothing to do
        }

        var payment = invoiceService.recordPayment(invoiceId, provider, providerRef, amount, currency);
        ledgerPostingService.postPaymentReceived(payment);
        invoiceService.applyPaymentToInvoiceStatus(invoiceId, amount);
        whatsAppNotifier.sendReceiptConfirmation(invoiceId, payment.getId());
    }
}
