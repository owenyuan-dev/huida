package com.huida.gateway.controller;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.filter.RequestTraceFilter;
import com.huida.gateway.security.JwtService;
import com.huida.gateway.security.RateLimiterService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Instant;
import java.util.*;

/**
 * 企业业务治理网关核心控制器：
 * 1) 校验 JWT 与 Reactive Redis 原子令牌桶限流（零 .block()）；
 * 2) 按用户所属 department_code 与 max_security_level 计算权限并下推至 Python AI 引擎实现前置硬过滤；
 * 3) 基于 WebFlux WebClient 实现零缓冲 SSE 流式问答透传与 X-Request-ID 全链路传递。
 */
@RestController
@RequestMapping("/api/gateway")
public class RagProxyController {

    private static final Logger log = LoggerFactory.getLogger(RagProxyController.class);
    private static final long KB_CACHE_TTL_MS = 15_000L;

    private final WebClient ragWebClient;
    private final JwtService jwtService;
    private final RateLimiterService rateLimiter;
    private final GatewayProperties properties;
    private volatile List<Map<String, Object>> cachedKbs = List.of();
    private volatile long cachedKbsExpiresAtMs = 0L;

    public RagProxyController(
            WebClient ragWebClient,
            JwtService jwtService,
            RateLimiterService rateLimiter,
            GatewayProperties properties
    ) {
        this.ragWebClient = ragWebClient;
        this.jwtService = jwtService;
        this.rateLimiter = rateLimiter;
        this.properties = properties;
    }

    @GetMapping("/health")
    public Mono<Map<String, Object>> health() {
        return ragWebClient.get()
                .uri("/api/v1/health")
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .map(downstream -> Map.<String, Object>of(
                        "gateway", "spring-boot-3-webflux",
                        "status", "ok",
                        "ai_engine", downstream
                ))
                .onErrorResume(ex -> {
                    log.warn("AI engine health check failed: {}", ex.getClass().getSimpleName());
                    return Mono.just(Map.of(
                            "gateway", "spring-boot-3-webflux",
                            "status", "degraded",
                            "error", "ai_engine_unreachable"
                    ));
                });
    }

    @GetMapping("/kbs")
    public Mono<Map<String, Object>> listAuthorizedKbs(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        return fetchAllKbs().map(all -> {
            List<Map<String, Object>> allowed = filterKbsByRole(all, user);
            return Map.of(
                    "items", allowed,
                    "user", user.username(),
                    "role", user.role(),
                    "max_security_level", user.maxSecurityLevel()
            );
        });
    }

    @PostMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<DataBuffer> streamChat(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        return enforceRateLimit("chat", user, exchange)
                .then(resolveAuthorizedPayload(body, user))
                .flatMapMany(authorizedPayload -> {
                    log.info("[AUDIT] request_id={} SSE Chat user={} role={} max_sec={} kb_ids={}",
                            requestId, user.username(), user.role(), user.maxSecurityLevel(), authorizedPayload.get("kb_ids"));
                    return ragWebClient.post()
                            .uri("/api/v1/chat/stream")
                            .headers(h -> applyIdentityHeaders(h, user, requestId))
                            .contentType(MediaType.APPLICATION_JSON)
                            .accept(MediaType.TEXT_EVENT_STREAM)
                            .bodyValue(authorizedPayload)
                            .retrieve()
                            .bodyToFlux(DataBuffer.class);
                });
    }

    @PostMapping("/chat")
    public Mono<Map<String, Object>> syncChat(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        return enforceRateLimit("chat", user, exchange)
                .then(resolveAuthorizedPayload(body, user))
                .flatMap(authorizedPayload -> {
                    log.info("[AUDIT] request_id={} Sync Chat user={} role={} max_sec={} kb_ids={}",
                            requestId, user.username(), user.role(), user.maxSecurityLevel(), authorizedPayload.get("kb_ids"));
                    return ragWebClient.post()
                            .uri("/api/v1/chat")
                            .headers(h -> applyIdentityHeaders(h, user, requestId))
                            .contentType(MediaType.APPLICATION_JSON)
                            .bodyValue(authorizedPayload)
                            .retrieve()
                            .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {});
                });
    }

    @PostMapping("/debug/retrieve")
    public Mono<Map<String, Object>> debugRetrieve(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        if (!user.isAdmin()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "仅管理员可使用检索调试接口");
        }
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        return enforceRateLimit("debug", user, exchange)
                .then(resolveAuthorizedPayload(body, user))
                .flatMap(authorizedPayload ->
                        ragWebClient.post()
                                .uri("/api/v1/debug/retrieve")
                                .headers(h -> {
                                    applyIdentityHeaders(h, user, requestId);
                                    if (properties.getAdminApiKey() != null && !properties.getAdminApiKey().isBlank()) {
                                        h.set("X-Admin-Key", properties.getAdminApiKey());
                                    }
                                })
                                .contentType(MediaType.APPLICATION_JSON)
                                .bodyValue(authorizedPayload)
                                .retrieve()
                                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                );
    }

    public static List<Long> computeAuthorizedKbIds(
            List<Map<String, Object>> allKbs,
            JwtService.UserPrincipal user,
            List<Long> requestedKbIds
    ) {
        List<Map<String, Object>> visibleKbs = filterKbsByRole(allKbs, user);
        Set<Long> allowedIds = new LinkedHashSet<>();
        for (Map<String, Object> kb : visibleKbs) {
            Object idObj = kb.get("id");
            if (idObj instanceof Number num) {
                allowedIds.add(num.longValue());
            }
        }
        if (requestedKbIds == null || requestedKbIds.isEmpty()) {
            return new ArrayList<>(allowedIds);
        }
        List<Long> intersection = new ArrayList<>();
        for (Long reqId : requestedKbIds) {
            if (allowedIds.contains(reqId)) {
                intersection.add(reqId);
            }
        }
        return intersection;
    }

    private static List<Map<String, Object>> filterKbsByRole(
            List<Map<String, Object>> allKbs,
            JwtService.UserPrincipal user
    ) {
        if (user.isAdmin()) {
            return allKbs;
        }
        List<Map<String, Object>> filtered = new ArrayList<>();
        for (Map<String, Object> kb : allKbs) {
            String dept = String.valueOf(kb.getOrDefault("department_code", "default"));
            if (user.allowedDepartments().contains(dept)) {
                filtered.add(kb);
            }
        }
        return filtered;
    }

    private static void applyIdentityHeaders(HttpHeaders headers, JwtService.UserPrincipal user, String requestId) {
        if (requestId != null && !requestId.isBlank()) {
            headers.set(RequestTraceFilter.REQUEST_ID_HEADER, requestId);
        }
        headers.set("X-User-Id", user.username());
        headers.set("X-User-Role", user.role());
        headers.set("X-Allowed-Departments", String.join(",", user.allowedDepartments()));
        headers.set("X-Max-Security-Level", String.valueOf(user.maxSecurityLevel()));
    }

    @SuppressWarnings("unchecked")
    private Mono<List<Map<String, Object>>> fetchAllKbs() {
        long now = Instant.now().toEpochMilli();
        if (now < cachedKbsExpiresAtMs && !cachedKbs.isEmpty()) {
            return Mono.just(cachedKbs);
        }
        return ragWebClient.get()
                .uri("/api/v1/kbs")
                .headers(h -> {
                    if (properties.getAdminApiKey() != null && !properties.getAdminApiKey().isBlank()) {
                        h.set("X-Admin-Key", properties.getAdminApiKey());
                    }
                })
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .map(resp -> {
                    List<Map<String, Object>> items = (List<Map<String, Object>>) resp.getOrDefault("items", List.of());
                    cachedKbs = items;
                    cachedKbsExpiresAtMs = Instant.now().toEpochMilli() + KB_CACHE_TTL_MS;
                    return items;
                });
    }

    @ExceptionHandler(WebClientResponseException.class)
    public Mono<org.springframework.http.ResponseEntity<String>> handleDownstreamError(WebClientResponseException ex) {
        return Mono.just(org.springframework.http.ResponseEntity
                .status(ex.getStatusCode())
                .contentType(MediaType.APPLICATION_JSON)
                .body(ex.getResponseBodyAsString()));
    }

    private Mono<Map<String, Object>> resolveAuthorizedPayload(
            Map<String, Object> rawBody,
            JwtService.UserPrincipal user
    ) {
        List<Long> requested = extractRequestedKbIds(rawBody.get("kb_ids"));
        return fetchAllKbs().map(allKbs -> {
            List<Long> authorizedIds = computeAuthorizedKbIds(allKbs, user, requested);
            if (authorizedIds.isEmpty()) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN, "当前角色无权访问所选知识库");
            }
            Map<String, Object> enriched = new HashMap<>(rawBody);
            enriched.put("kb_ids", authorizedIds);
            enriched.put("user_id", user.username());
            enriched.put("max_security_level", user.maxSecurityLevel());
            return enriched;
        });
    }

    private List<Long> extractRequestedKbIds(Object raw) {
        if (!(raw instanceof List<?> list)) {
            return List.of();
        }
        List<Long> ids = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Number n) {
                ids.add(n.longValue());
            } else if (item instanceof String s && !s.isBlank()) {
                try {
                    ids.add(Long.parseLong(s.trim()));
                } catch (NumberFormatException ex) {
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "kb_ids 包含非法的知识库 ID");
                }
            } else {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "kb_ids 包含非法的知识库 ID");
            }
        }
        return ids;
    }

    private JwtService.UserPrincipal requireUser(String authHeader) {
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "未登录或缺少 Bearer Token");
        }
        try {
            return jwtService.parseToken(authHeader.substring(7));
        } catch (Exception ex) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "无效的访问令牌");
        }
    }

    private Mono<Void> enforceRateLimit(String routeGroup, JwtService.UserPrincipal user, ServerWebExchange exchange) {
        return rateLimiter.acquire(routeGroup, user.username()).flatMap(decision -> {
            exchange.getResponse().getHeaders().set("X-RateLimit-Remaining", String.valueOf(decision.remaining()));
            if (!decision.allowed()) {
                exchange.getResponse().getHeaders().set("Retry-After", String.valueOf(Math.max(1L, decision.retryAfterSeconds())));
                return Mono.error(new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "请求过于频繁，请稍后再试"));
            }
            return Mono.empty();
        });
    }
}
