package com.kbqa.gateway;

import com.kbqa.gateway.config.GatewayProperties;
import com.kbqa.gateway.controller.RagProxyController;
import com.kbqa.gateway.security.JwtService;
import com.kbqa.gateway.security.RateLimiterService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class GatewaySecurityTests {

    @Autowired
    private WebTestClient webTestClient;

    @Autowired
    private JwtService jwtService;

    @Test
    void jwtRoundTripPreservesRoleAndDepartments() {
        var principal = new JwtService.UserPrincipal("rd_user", "ROLE_RD", List.of("default", "rd_dept"));
        String token = jwtService.generateToken(principal);
        var parsed = jwtService.parseToken(token);
        assertThat(parsed.username()).isEqualTo("rd_user");
        assertThat(parsed.role()).isEqualTo("ROLE_RD");
        assertThat(parsed.allowedDepartments()).containsExactly("default", "rd_dept");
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
    void loginEndpointIssuesValidBearerToken() {
        webTestClient.post()
                .uri("/api/gateway/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("username", "rd_user", "password", "123456"))
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.token").isNotEmpty()
                .jsonPath("$.role").isEqualTo("ROLE_RD");
    }
}
