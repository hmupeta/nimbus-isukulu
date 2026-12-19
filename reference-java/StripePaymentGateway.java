
package com.schoolerp.payments;

import com.stripe.Stripe;
import com.stripe.model.checkout.Session;
import com.stripe.param.checkout.SessionCreateParams;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Stripe Checkout adapter. Each tenant can have its own Stripe account
 * (Stripe Connect) or you can run one platform account and record which
 * school a payment belongs to via metadata — decide this based on
 * whether schools need their own payout bank accounts (likely yes).
 */
@Component
public class StripePaymentGateway implements PaymentGateway {

    private final TenantPaymentConfigRepository configRepository;

    public StripePaymentGateway(TenantPaymentConfigRepository configRepository) {
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "STRIPE"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        Stripe.apiKey = configRepository.getStripeSecretKey(tenantId); // per-tenant key

        long amountMinor = amount.movePointRight(2).longValueExact(); // e.g. ZMW/USD -> cents

        try {
            SessionCreateParams params = SessionCreateParams.builder()
                    .setMode(SessionCreateParams.Mode.PAYMENT)
                    .setSuccessUrl("https://app.example.com/pay/success?invoice=" + invoiceId)
                    .setCancelUrl("https://app.example.com/pay/cancel?invoice=" + invoiceId)
                    .putMetadata("tenant_id", tenantId.toString())
                    .putMetadata("invoice_id", invoiceId.toString())
                    .addLineItem(SessionCreateParams.LineItem.builder()
                            .setQuantity(1L)
                            .setPriceData(SessionCreateParams.LineItem.PriceData.builder()
                                    .setCurrency(currency.toLowerCase())
                                    .setUnitAmount(amountMinor)
                                    .setProductData(SessionCreateParams.LineItem.PriceData.ProductData.builder()
                                            .setName("School fees - invoice " + invoiceId)
                                            .build())
                                    .build())
                            .build())
                    .build();

            Session session = Session.create(params);
            return new CheckoutSession(session.getUrl(), session.getId());
        } catch (Exception e) {
            throw new PaymentGatewayException("Stripe checkout creation failed", e);
        }
    }

    /**
     * Called from the Stripe webhook controller after verifying the
     * 'Stripe-Signature' header with Webhook.constructEvent(...) and the
     * tenant's webhook secret. On checkout.session.completed, extract
     * invoice_id from metadata and session.id as the provider_ref, then
     * call PaymentWebhookHandler.handleSuccessfulPayment(...).
     */
}
