
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.UUID;

/**
 * One interface, one adapter per provider (Stripe, PayPal, MTN MoMo,
 * Airtel Money...). Controllers and services depend only on this —
 * never on a specific provider's SDK types — so adding a provider
 * later doesn't touch calling code.
 */
public interface PaymentGateway {

    String providerName(); // "STRIPE", "PAYPAL", "MTN_MOMO", "AIRTEL_MONEY"

    /** Starts a payment and returns a redirect/checkout URL for the guardian. */
    CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency);

    record CheckoutSession(String checkoutUrl, String providerRef) {}
}
