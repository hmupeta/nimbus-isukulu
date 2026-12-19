
package com.schoolerp.messaging;

import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Thin client for the WhatsApp Cloud API. Each tenant (school) should have
 * its own phone_number_id and access_token, stored encrypted and looked up
 * via TenantContext — a hardcoded single-tenant config won't work once you
 * have more than one school sending messages.
 *
 * IMPORTANT: outside the 24-hour customer service window (i.e. the parent
 * hasn't messaged you recently), Meta only allows pre-approved MESSAGE
 * TEMPLATES, not free-form text. Apply for template approval early —
 * it can take several days — before you need it in production.
 */
@Component
public class WhatsAppClient {

    private final RestClient restClient;

    @Value("${whatsapp.api.base-url:https://graph.facebook.com/v19.0}")
    private String baseUrl;

    public WhatsAppClient(RestClient.Builder builder) {
        this.restClient = builder.build();
    }

    /** Sends an approved template message, e.g. "invoice_notice" or "payment_receipt". */
    public void sendTemplate(String phoneNumberId, String accessToken, String toE164,
                              String templateName, String languageCode, List<String> bodyParams) {

        Map<String, Object> component = Map.of(
                "type", "body",
                "parameters", bodyParams.stream()
                        .map(p -> Map.of("type", "text", "text", p))
                        .toList()
        );

        Map<String, Object> payload = Map.of(
                "messaging_product", "whatsapp",
                "to", toE164,
                "type", "template",
                "template", Map.of(
                        "name", templateName,
                        "language", Map.of("code", languageCode),
                        "components", List.of(component)
                )
        );

        restClient.post()
                .uri(baseUrl + "/{phoneNumberId}/messages", phoneNumberId)
                .header("Authorization", "Bearer " + accessToken)
                .header("Content-Type", "application/json")
                .body(payload)
                .retrieve()
                .toBodilessEntity();
    }
}
