
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Airtel Money (Zambia) adapter. Same tenancy rule as MTN: credentials
 * pulled fresh per tenantId, never shared or cached across schools.
 */
@Component
public class AirtelMoneyPaymentGateway implements PaymentGateway {

    private final RestClient restClient;
    private final TenantPaymentConfigRepository configRepository;

    public AirtelMoneyPaymentGateway(RestClient.Builder builder, TenantPaymentConfigRepository configRepository) {
        this.restClient = builder.baseUrl("https://openapi.airtel.africa").build();
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "AIRTEL_MONEY"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        var config = configRepository.getAirtelConfig(tenantId);
        String referenceId = UUID.randomUUID().toString();
        String accessToken = fetchAccessToken(config);

        Map<String, Object> body = Map.of(
                "reference", invoiceId.toString(),
                "subscriber", Map.of("country", config.country(), "currency", currency, "msisdn", "PARENT_PHONE_HERE"),
                "transaction", Map.of(
                        "amount", amount.toPlainString(),
                        "country", config.country(),
                        "currency", currency,
                        "id", referenceId
                )
        );

        restClient.post()
                .uri("/merchant/v1/payments/")
                .header("Authorization", "Bearer " + accessToken)
                .header("X-Country", config.country())
                .header("X-Currency", currency)
                .header("Content-Type", "application/json")
                .body(body)
                .retrieve()
                .toBodilessEntity();

        return new CheckoutSession(null, referenceId); // USSD prompt, like MTN
    }

    private String fetchAccessToken(TenantPaymentConfigRepository.AirtelConfig config) {
        var response = restClient.post()
                .uri("/auth/oauth2/token")
                .header("Content-Type", "application/json")
                .body(Map.of(
                        "client_id", config.clientId(),
                        "client_secret", config.clientSecret(),
                        "grant_type", "client_credentials"))
                .retrieve()
                .body(Map.class);
        return (String) response.get("access_token");
    }

    // Poll GET /standard/v1/payments/{referenceId} or use Airtel's callback
    // URL (configured per merchant) -> on SUCCESS call
    // PaymentWebhookHandler.handleSuccessfulPayment(tenantId, "AIRTEL_MONEY", ...).
}
