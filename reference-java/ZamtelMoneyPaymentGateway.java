
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Zamtel Kwacha adapter for Zambia. There's no single official public SDK
 * the way MTN/Airtel publish one — most integrators go through an
 * aggregator (MoneyUnify, Sparco, EBANX) that already covers Zamtel plus
 * MTN and Airtel under one contract. This adapter assumes a direct
 * merchant API; swap the base URL/payload for your chosen aggregator if
 * you go that route instead — the PaymentGateway interface doesn't change
 * either way.
 *
 * Multi-tenancy: same rule as every other provider here — merchant code
 * and API key are resolved per tenantId on every call, never shared.
 */
@Component
public class ZamtelMoneyPaymentGateway implements PaymentGateway {

    private final RestClient restClient;
    private final TenantPaymentConfigRepository configRepository;

    public ZamtelMoneyPaymentGateway(RestClient.Builder builder, TenantPaymentConfigRepository configRepository) {
        this.restClient = builder.baseUrl("https://api.zamtel.zm").build(); // placeholder - confirm real host
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "ZAMTEL_MONEY"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        var config = configRepository.getZamtelConfig(tenantId);
        String referenceId = UUID.randomUUID().toString();

        Map<String, Object> body = Map.of(
                "merchantCode", config.merchantCode(),
                "reference", referenceId,
                "amount", amount.toPlainString(),
                "currency", currency,
                "narration", "Invoice " + invoiceId,
                "callbackUrl", config.callbackUrl(),
                "msisdn", "PARENT_PHONE_HERE"
        );

        restClient.post()
                .uri("/paybill/v1/checkout")
                .header("Authorization", "Bearer " + config.apiKey())
                .header("Content-Type", "application/json")
                .body(body)
                .retrieve()
                .toBodilessEntity();

        return new CheckoutSession(null, referenceId); // USSD prompt, like MTN/Airtel
    }

    // Zamtel (or your chosen aggregator) posts a callback to config.callbackUrl()
    // on completion. That controller verifies the payload, then calls
    // PaymentWebhookHandler.handleSuccessfulPayment(tenantId, "ZAMTEL_MONEY", ...).
}
