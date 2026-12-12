package com.kbqa.gateway.controller;

import com.kbqa.gateway.security.JwtService;
import com.kbqa.gateway.security.RateLimiterService;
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
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Instant;
import java.util.*;

/**
 * 企业业务治理网关核心控制器：
 * 1) 校验 JWT 与滑动窗口限流；
 * 2) 按用户所属 department_code 计算有权限访问的 kb_ids 交集，下推至 Python RAG 引擎实现前置权限过滤；
 * 3) 基于 WebFlux WebClient 实现零缓冲 SSE 流式问答透传。
 */
@RestController
@RequestMapping("/api/gateway")
public class RagProxyController {

    private static final Logger log = LoggerFactory.getLogger(RagProxyController.class);

    private static final long KB_CACHE_TTL_MS = 15_000L;

    private final WebClient ragWebClient;
    private final JwtService jwtService;
    private final RateLimiterService rateLimiter;
    private volatile List<Map<String, Object>> cachedKbs = List.of();
    private volatile long cachedKbsExpiresAtMs = 0L;

    public RagProxyController(WebClient ragWebClient, JwtService jwtService, RateLimiterService rateLimiter) {
        this.ragWebClient = ragWebClient;
        this.jwtService = jwtService;
        this.rateLimiter = rateLimiter;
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
                        "rag_engine", downstream
                ))
                .onErrorResume(ex -> Mono.just(Map.of(
                        "gateway", "spring-boot-3-webflux",
                        "status", "degraded",
                        "error", ex.getMessage()
                )));
    }

    @GetMapping("/kbs")
    public Mono<Map<String, Object>> listAuthorizedKbs(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        return fetchAllKbs().map(all -> {
            List<Map<String, Object>> allowed = filterKbsByRole(all, user);
            return Map.of("items", allowed, "user", user.username(), "role", user.role());
        });
    }

    @PostMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<DataBuffer> streamChat(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        enforceRateLimit(user);

        return resolveAuthorizedPayload(body, user).flatMapMany(authorizedPayload -> {
            log.info("[AUDIT] SSE Chat user={} role={} kb_ids={}",
                    user.username(), user.role(), authorizedPayload.get("kb_ids"));
            return ragWebClient.post()
                    .uri("/api/v1/chat/stream")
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
            @RequestBody Map<String, Object> body
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        enforceRateLimit(user);

        return resolveAuthorizedPayload(body, user).flatMap(authorizedPayload -> {
            log.info("[AUDIT] Sync Chat user={} role={} kb_ids={}",
                    user.username(), user.role(), authorizedPayload.get("kb_ids"));
            return ragWebClient.post()
                    .uri("/api/v1/chat")
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(authorizedPayload)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {});
        });
    }

    @PostMapping("/debug/retrieve")
    public Mono<Map<String, Object>> debugRetrieve(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        enforceRateLimit(user);

        return resolveAuthorizedPayload(body, user).flatMap(authorizedPayload ->
                ragWebClient.post()
                        .uri("/api/v1/debug/retrieve")
                        .contentType(MediaType.APPLICATION_JSON)
                        .bodyValue(authorizedPayload)
                        .retrieve()
                        .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
        );
    }

    /**
     * 核心 RBAC 知识库权限计算：将用户请求中的 kb_ids 与角色允许的知识库集合取交集，杜绝越权检索。
     */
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

    @SuppressWarnings("unchecked")
    private Mono<List<Map<String, Object>>> fetchAllKbs() {
        long now = Instant.now().toEpochMilli();
        if (now < cachedKbsExpiresAtMs && !cachedKbs.isEmpty()) {
            return Mono.just(cachedKbs);
        }
        return ragWebClient.get()
                .uri("/api/v1/kbs")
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

    private void enforceRateLimit(JwtService.UserPrincipal user) {
        if (!rateLimiter.tryAcquire(user.username())) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "请求过于频繁，请稍后再试");
        }
    }
}
