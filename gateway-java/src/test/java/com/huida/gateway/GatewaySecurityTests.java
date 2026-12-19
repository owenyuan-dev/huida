package com.huida.gateway;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.controller.RagProxyController;
import com.huida.gateway.security.JwtService;
import com.huida.gateway.security.RateLimiterService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.defaults.metrics.export.enabled=true",
                "management.prometheus.metrics.export.enabled=true"
        }
)
@AutoConfigureWebTestClient
class GatewaySecurityTests {

    @Autowired
    private WebTestClient webTestClient;

    @Autowired
    private JwtService jwtService;

    @Test
    void jwtRoundTripPreservesRoleDepartmentsAndSecurityLevel() {
        var principal = new JwtService.UserPrincipal("rd_user", "ROLE_RD", List.of("public", "default", "rd_dept"), 2);
        String token = jwtService.generateToken(principal);
        var parsed = jwtService.parseToken(token);
        assertThat(parsed.username()).isEqualTo("rd_user");
        assertThat(parsed.role()).isEqualTo("ROLE_RD");
        assertThat(parsed.allowedDepartments()).containsExactly("public", "default", "rd_dept");
        assertThat(parsed.maxSecurityLevel()).isEqualTo(2);
    }

    @Test
    void rbacFiltersOutUnauthorizedDepartmentKbs() {
        List<Map<String, Object>> allKbs = List.of(
                Map.of("id", 1L, "name", "公共库", "department_code", "default"),
                Map.of("id", 2L, "name", "研发库", "department_code", "rd_dept"),
                Map.of("id", 3L, "name", "运营库", "department_code", "ops_dept")
        );
        var rdUser = new JwtService.UserPrincipal("rd_user", "ROLE_RD", List.of("default", "rd_dept"));
        var admin = new JwtService.UserPrincipal("admin", "ROLE_ADMIN", List.of("*"));

        // rd_user 请求 [2, 3] 时，应剔除无权的运营库 3
        assertThat(RagProxyController.computeAuthorizedKbIds(allKbs, rdUser, List.of(2L, 3L)))
                .containsExactly(2L);
        // rd_user 不传 kb_ids 时，仅下发有权的 [1, 2]
        assertThat(RagProxyController.computeAuthorizedKbIds(allKbs, rdUser, List.of()))
                .containsExactly(1L, 2L);
        // admin 可访问全部 [1, 2, 3]
        assertThat(RagProxyController.computeAuthorizedKbIds(allKbs, admin, List.of()))
                .containsExactly(1L, 2L, 3L);
    }

    @Test
    void slidingWindowRateLimiterEnforcesCap() {
        GatewayProperties props = new GatewayProperties();
        props.getRateLimit().setRequestsPerMinute(2);
        RateLimiterService limiter = new RateLimiterService(props);

        assertThat(limiter.tryAcquire("u1")).isTrue();
        assertThat(limiter.tryAcquire("u1")).isTrue();
        assertThat(limiter.tryAcquire("u1")).isFalse();
        assertThat(limiter.tryAcquire("u2")).isTrue();
    }

    @Test
    void loginEndpointIssuesValidBearerTokenAndRequestId() {
        webTestClient.post()
                .uri("/api/gateway/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("username", "rd_user", "password", "123456"))
                .exchange()
                .expectStatus().isOk()
                .expectHeader().exists("X-Request-ID")
                .expectHeader().valueEquals("X-API-Version", "v1")
                .expectBody()
                .jsonPath("$.token").isNotEmpty()
                .jsonPath("$.role").isEqualTo("ROLE_RD")
                .jsonPath("$.max_security_level").isEqualTo(2);
    }

    @Test
    void nonAdminCannotAccessDebugRetrieveAndMalformedRequestIdIsSanitized() {
        var staffToken = jwtService.generateToken(
                new JwtService.UserPrincipal("staff", "ROLE_STAFF", List.of("public"), 1));

        webTestClient.post()
                .uri("/api/gateway/debug/retrieve")
                .header("Authorization", "Bearer " + staffToken)
                .header("X-Request-ID", "bad\",\"evil\":1")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("query", "test"))
                .exchange()
                .expectStatus().isForbidden()
                .expectHeader().value("X-Request-ID", val -> assertThat(val).doesNotContain("\""));
    }

    @Test
    void prometheusEndpointExposesJvmAndHttpMetrics() {
        webTestClient.get()
                .uri("/actuator/prometheus")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .value(body -> assertThat(body).contains("jvm_"));
    }
}
