
package com.schoolerp.payments;

import java.util.UUID;

/**
 * MULTI-TENANCY FOR MOBILE MONEY, SUMMARISED:
 *
 * Each school is its own merchant with its own MoMo/Airtel subscription
 * keys and callback credentials — exactly like Stripe/PayPal above. This
 * repository is the ONLY place those secrets are read from, looked up by
 * tenantId every single call. Nothing is cached in a static field or
 * injected as a single app-wide config, because that would leak school A's
 * collections into school B's account.
 *
 * Storage: a 'tenant_payment_configs' table (tenant_id, provider, config
 * jsonb) with the same RLS policy as every other tenant table, and the
 * jsonb values encrypted at the application layer before insert (e.g. with
 * a per-tenant data key via AWS KMS/GCP KMS), not stored as plaintext.
 */
public interface TenantPaymentConfigRepository {

    record MomoConfig(String subscriptionKey, String apiUser, String apiKey, String targetEnvironment) {}
    record AirtelConfig(String clientId, String clientSecret, String country) {}
    record ZamtelConfig(String apiKey, String merchantCode, String callbackUrl) {}
    record PayPalCredentials(String clientId, String secret) {
        String basicAuthHeader() {
            return java.util.Base64.getEncoder().encodeToString((clientId + ":" + secret).getBytes());
        }
    }

    MomoConfig getMomoConfig(UUID tenantId);
    AirtelConfig getAirtelConfig(UUID tenantId);
    ZamtelConfig getZamtelConfig(UUID tenantId);
    String getStripeSecretKey(UUID tenantId);
    PayPalCredentials getPayPalCredentials(UUID tenantId);
}
