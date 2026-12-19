
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * MTN Mobile Money (Collections API) adapter for Zambia.
 *
 * Multi-tenancy: subscriptionKey/apiUser/apiKey are fetched per tenantId
 * on every call via TenantPaymentConfigRepository — never a shared static
 * key. The provider_ref we hand back (MTN's "X-Reference-Id", a UUID WE
 * generate) is what the payments.provider_ref idempotency constraint
 * keys on, scoped by tenant_id, so two schools could theoretically
 * collide on a reference id and still never cross-contaminate each
 * other's payment rows.
 *
 * Flow: requestToPay (parent gets a USSD prompt on their phone to approve)
 * -> poll or webhook -> PaymentWebhookHandler.handleSuccessfulPayment(...).
 *
 * NOTE: verify current MTN MoMo API availability/terms for Zambia directly
 * with MTN, or evaluate an aggregator (Flutterwave, DPO, Lipila) that
 * already holds the compliance relationship — often faster to integrate
 * and fewer moving parts than a direct MTN contract.
 */
@Component
public class MtnMomoPaymentGateway implements PaymentGateway {

    private final RestClient restClient;
    private final TenantPaymentConfigRepository configRepository;

    public MtnMomoPaymentGateway(RestClient.Builder builder, TenantPaymentConfigRepository configRepository) {
        this.restClient = builder.baseUrl("https://sandbox.momodeveloper.mtn.com").build();
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "MTN_MOMO"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        var config = configRepository.getMomoConfig(tenantId); // per-tenant credentials
        String referenceId = UUID.randomUUID().toString();
        String accessToken = fetchAccessToken(config);

        Map<String, Object> body = Map.of(
                "amount", amount.toPlainString(),
                "currency", currency,
                "externalId", invoiceId.toString(),
                "payer", Map.of("partyIdType", "MSISDN", "partyId", "PARENT_PHONE_HERE"),
                "payerMessage", "School fees payment",
                "payeeNote", "Invoice " + invoiceId
        );

        restClient.post()
                .uri("/collection/v1_0/requesttopay")
                .header("Authorization", "Bearer " + accessToken)
                .header("X-Reference-Id", referenceId)
                .header("X-Target-Environment", config.targetEnvironment())
                .header("Ocp-Apim-Subscription-Key", config.subscriptionKey())
                .header("Content-Type", "application/json")
                .body(body)
                .retrieve()
                .toBodilessEntity();

        // No redirect URL here — the parent approves via a USSD/app prompt
        // on their phone. checkoutUrl is unused for this provider.
        return new CheckoutSession(null, referenceId);
    }

    private String fetchAccessToken(TenantPaymentConfigRepository.MomoConfig config) {
        var response = restClient.post()
                .uri("/collection/token/")
                .header("Ocp-Apim-Subscription-Key", config.subscriptionKey())
                .header("Authorization", "Basic " +
                        java.util.Base64.getEncoder().encodeToString(
                                (config.apiUser() + ":" + config.apiKey()).getBytes()))
                .retrieve()
                .body(Map.class);
        return (String) response.get("access_token");
    }

    /**
     * Call this on a schedule (MTN collections are poll-based in sandbox;
     * production may offer callbacks) with the stored referenceId:
     * GET /collection/v1_0/requesttopay/{referenceId}
     * On status SUCCESSFUL, call PaymentWebhookHandler.handleSuccessfulPayment(
     *   tenantId, "MTN_MOMO", referenceId, invoiceId, amount, currency).
     * The handler's idempotency check makes repeated polls harmless.
     */
}
