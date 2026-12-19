
package com.schoolerp.payments;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Picks the right adapter by provider name. This is the one place that
 * knows all providers exist; everything else (controllers, services)
 * just asks for "STRIPE" or "MTN_MOMO" and gets the right gateway back.
 *
 * Tenancy note: the factory itself holds no tenant state — tenantId is
 * passed through to createCheckout() on every call, where each adapter
 * resolves that tenant's own credentials. The factory is safe to share
 * as a singleton across all tenants.
 */
@Component
public class PaymentGatewayFactory {

    private final Map<String, PaymentGateway> gatewaysByName;

    public PaymentGatewayFactory(List<PaymentGateway> gateways) {
        this.gatewaysByName = gateways.stream()
                .collect(java.util.stream.Collectors.toMap(PaymentGateway::providerName, g -> g));
    }

    public PaymentGateway get(String providerName) {
        PaymentGateway gateway = gatewaysByName.get(providerName);
        if (gateway == null) {
            throw new IllegalArgumentException("Unknown payment provider: " + providerName);
        }
        return gateway;
    }
}
