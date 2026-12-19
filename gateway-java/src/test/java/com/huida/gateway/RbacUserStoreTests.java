package com.huida.gateway;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.security.RbacUserStore;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class RbacUserStoreTests {

    @Test
    void developmentAllowsDemoAccountsByDefault() {
        GatewayProperties properties = new GatewayProperties();
        properties.setAppEnv("development");
        RbacUserStore store = new RbacUserStore(properties);

        assertThat(store.authenticate("admin", "123456")).isPresent();
        assertThat(store.authenticate("staff", "123456")).isPresent();
        assertThat(store.authenticate("staff", "wrong-password")).isEmpty();
    }

    @Test
    void productionRejectsDemoAccountsEvenWhenSwitchIsExplicitlyEnabled() {
        GatewayProperties properties = new GatewayProperties();
        properties.setAppEnv("production");
        properties.setDemoAccountsEnabled(true);
        RbacUserStore store = new RbacUserStore(properties);

        assertThat(store.authenticate("admin", "123456")).isEmpty();
        assertThat(store.authenticate("staff", "123456")).isEmpty();
    }

    @Test
    void developmentCanOptOutOfDemoAccounts() {
        GatewayProperties properties = new GatewayProperties();
        properties.setAppEnv("development");
        properties.setDemoAccountsEnabled(false);
        RbacUserStore store = new RbacUserStore(properties);

        assertThat(store.authenticate("admin", "123456")).isEmpty();
    }
}
