
package com.schoolerp.payments;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * PayPal Orders v2 adapter. PayPal's REST API doesn't need an SDK —
 * plain REST calls are simplest. Flow: create an order, redirect the
 * guardian to the 'approve' link PayPal returns, then PayPal calls your
 * webhook (CHECKOUT.ORDER.APPROVED / PAYMENT.CAPTURE.COMPLETED).
 */
@Component
public class PayPalPaymentGateway implements PaymentGateway {

    private final RestClient restClient;
    private final TenantPaymentConfigRepository configRepository;

    public PayPalPaymentGateway(RestClient.Builder builder, TenantPaymentConfigRepository configRepository) {
        this.restClient = builder.baseUrl("https://api-m.paypal.com").build();
        this.configRepository = configRepository;
    }

    @Override
    public String providerName() { return "PAYPAL"; }

    @Override
    public CheckoutSession createCheckout(UUID tenantId, UUID invoiceId, BigDecimal amount, String currency) {
        String accessToken = fetchAccessToken(tenantId);

        Map<String, Object> order = Map.of(
                "intent", "CAPTURE",
                "purchase_units", java.util.List.of(Map.of(
                        "reference_id", invoiceId.toString(),
                        "amount", Map.of(
                                "currency_code", currency,
                                "value", amount.toPlainString()
                        )
                )),
                "application_context", Map.of(
                        "return_url", "https://app.example.com/pay/success?invoice=" + invoiceId,
                        "cancel_url", "https://app.example.com/pay/cancel?invoice=" + invoiceId
                )
        );

        var response = restClient.post()
                .uri("/v2/checkout/orders")
                .header("Authorization", "Bearer " + accessToken)
                .header("Content-Type", "application/json")
                .body(order)
                .retrieve()
                .body(Map.class);

        String orderId = (String) response.get("id");
        String approveUrl = ((java.util.List<Map<String, Object>>) response.get("links")).stream()
                .filter(l -> "approve".equals(l.get("rel")))
                .map(l -> (String) l.get("href"))
                .findFirst()
                .orElseThrow();

        return new CheckoutSession(approveUrl, orderId);
    }

    private String fetchAccessToken(UUID tenantId) {
        var creds = configRepository.getPayPalCredentials(tenantId); // clientId + secret, per tenant
        var response = restClient.post()
                .uri("/v1/oauth2/token")
                .header("Authorization", "Basic " + creds.basicAuthHeader())
                .header("Content-Type", "application/x-www-form-urlencoded")
                .body("grant_type=client_credentials")
                .retrieve()
                .body(Map.class);
        return (String) response.get("access_token");
    }

    // Webhook controller verifies the PayPal transmission signature, reads
    // reference_id (your invoice_id) and the capture id as provider_ref,
    // then calls PaymentWebhookHandler.handleSuccessfulPayment(...).
}
