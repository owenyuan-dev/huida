package com.huida.gateway;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.integration.PythonAiClient;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;

class PythonAiClientTests {

    @Test
    void fetchAllKbsSendsAdminKeyHeaderForProductionRbac() {
        AtomicReference<String> adminKeyHeader = new AtomicReference<>();
        WebClient webClient = WebClient.builder()
                .baseUrl("http://python.test")
                .exchangeFunction(request -> {
                    adminKeyHeader.set(request.headers().getFirst("X-Admin-Key"));
                    return Mono.just(ClientResponse.create(HttpStatus.OK)
                            .header("Content-Type", MediaType.APPLICATION_JSON_VALUE)
                            .body("{\"items\":[{\"id\":1,\"department_code\":\"public\"}]}")
                            .build());
                })
                .build();
        GatewayProperties properties = new GatewayProperties();
        properties.setAdminApiKey("test-admin-key-32-characters");

        List<Map<String, Object>> items = new PythonAiClient(webClient, properties).fetchAllKbs().block();

        assertThat(adminKeyHeader.get()).isEqualTo("test-admin-key-32-characters");
        assertThat(items).hasSize(1);
        assertThat(items.get(0).get("id")).isEqualTo(1);
    }

    @Test
    void fetchAllKbsFailsClosedToEmptyListOnUnauthorized() {
        WebClient webClient = WebClient.builder()
                .baseUrl("http://python.test")
                .exchangeFunction(request -> Mono.just(ClientResponse.create(HttpStatus.UNAUTHORIZED)
                        .header("Content-Type", MediaType.APPLICATION_JSON_VALUE)
                        .body("{\"detail\":\"缺少或无效的管理员 API Key\"}")
                        .build()))
                .build();
        GatewayProperties properties = new GatewayProperties();

        List<Map<String, Object>> items = new PythonAiClient(webClient, properties).fetchAllKbs().block();

        assertThat(items).isEmpty();
    }
}
