package com.huida.gateway.config;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class GatewayPropertiesTests {

    @Test
    void developmentAllowsDefaultSecrets() {
        GatewayProperties properties = new GatewayProperties();
        properties.setAppEnv("development");

        assertThatCode(properties::validateProductionSecrets).doesNotThrowAnyException();
    }

    @Test
    void productionRejectsDefaultJwtSecret() {
        GatewayProperties properties = production();
        properties.getJwt().setSecret("huida-enterprise-gateway-2026-hmac-sha256-secret-key-32bytes");

        assertThatThrownBy(properties::validateProductionSecrets)
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("GATEWAY_JWT_SECRET");
    }

    @Test
    void productionRejectsDefaultInternalToken() {
        GatewayProperties properties = production();
        properties.setInternalApiToken("huida-internal-dev-token-change-in-prod");

        assertThatThrownBy(properties::validateProductionSecrets)
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("INTERNAL_API_TOKEN");
    }

    @Test
    void productionRejectsMissingAdminKey() {
        GatewayProperties properties = production();
        properties.setAdminApiKey("");

        assertThatThrownBy(properties::validateProductionSecrets)
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("ADMIN_API_KEY");
    }

    @Test
    void productionAcceptsStrongSecrets() {
        GatewayProperties properties = production();

        assertThatCode(properties::validateProductionSecrets).doesNotThrowAnyException();
    }

    private static GatewayProperties production() {
        GatewayProperties properties = new GatewayProperties();
        properties.setAppEnv("production");
        properties.getJwt().setSecret("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef");
        properties.setInternalApiToken("internal-token-0123456789");
        properties.setAdminApiKey("admin-key-0123456789");
        return properties;
    }
}
