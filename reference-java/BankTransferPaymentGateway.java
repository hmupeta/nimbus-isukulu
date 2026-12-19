
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Bank-to-bank transfer "gateway". Unlike the others, there's no live API
 * call here in the common Zambian case: a parent does an EFT/RTGS transfer
 * from their own bank using the school's account details, and the school
 * reconciles it manually or via a bank statement feed.
 *
 * Two realistic ways to wire this in, same PaymentGateway interface either way:
 *
 * 1) MANUAL RECONCILIATION (simplest, works with any bank today):
 *    createCheckout() just returns the school's bank details + a reference
 *    the parent must quote. An admin later matches incoming bank statement
 *    lines to invoices and marks them paid, which should call
 *    PaymentWebhookHandler.handleSuccessfulPayment(tenantId, "BANK_TRANSFER", ...)
 *    the same as any webhook, with the bank's own transaction id as provider_ref.
 *
 * 2) STATEMENT/API FEED (e.g. a bank that offers a corporate API, or an
 *    aggregator like Flutterwave/DPO for virtual bank accounts per invoice):
 *    swap the body of createCheckout()/the reconciliation step for a real
 *    API call. The rest of the ledger/notification flow is unchanged.
 *
 * Start with (1); it needs no bank integration contract and still gives
 * guardians a transfer option on day one.
 */
@Component
public class BankTransferPaymentGateway implements PaymentGateway {

    private final TenantPaymentConfigRepository configRepository; // holds each school's bank account details

    public BankTransferPaymentGateway(TenantPaymentConfigRepository configRepository) {
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "BANK_TRANSFER"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        // No external call: generate a human-readable reference the parent
        // must quote on their transfer, and show the school's bank details
        // on the payment page instead of redirecting anywhere.
        String reference = "INV-" + invoiceId.toString().substring(0, 8).toUpperCase();
        return new CheckoutSession(null, reference);
    }

    // An admin UI action ("mark invoice paid by bank transfer", attaching a
    // bank reference and date) is what actually triggers
    // PaymentWebhookHandler.handleSuccessfulPayment(...) for this provider —
    // there's no automatic webhook under approach (1) above.
}
