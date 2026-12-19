package com.huida.gateway.controller;

import com.huida.gateway.filter.RequestTraceFilter;
import com.huida.gateway.integration.PythonAiClient;
import com.huida.gateway.security.JwtService;
import com.huida.gateway.security.RateLimiterService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * v2 LangGraph Agent 统一网关入口：
 * - JWT 鉴权 + Reactive Redis 原子限流；
 * - 强制计算部门有权访问的 kb_ids 交集防跨部门 RAG 越权（C1）；
 * - 按当前登录用户命名空间化 thread_id 防跨用户会话劫持（H2）；
 * - 服务端派生部门/密级头 + WebFlux 零缓冲 SSE 透传。
 */
@RestController
@RequestMapping("/api/gateway/agent")
public class AgentProxyController {

    private static final Logger log = LoggerFactory.getLogger(AgentProxyController.class);

    private final PythonAiClient pythonAiClient;
    private final JwtService jwtService;
    private final RateLimiterService rateLimiter;

    public AgentProxyController(
            PythonAiClient pythonAiClient,
            JwtService jwtService,
            RateLimiterService rateLimiter
    ) {
        this.pythonAiClient = pythonAiClient;
        this.jwtService = jwtService;
        this.rateLimiter = rateLimiter;
    }

    @GetMapping("/threads/{threadId}")
    public Mono<Map<String, Object>> getAgentThread(
            @PathVariable String threadId,
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        String prefix = "u:" + user.username() + ":";
        if (threadId == null || !threadId.startsWith(prefix)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "无权访问其他用户的会话线程");
        }
        return pythonAiClient.getAgentThread(threadId, user);
    }

    @PostMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<DataBuffer> streamAgent(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestBody Map<String, Object> body,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        Object queryObj = body.get("query");
        if (!(queryObj instanceof String q) || q.isBlank() || q.length() > 2000) {
            return Flux.error(new ResponseStatusException(HttpStatus.BAD_REQUEST, "query 不能为空且长度不可超过 2000"));
        }

        List<Long> requestedKbIds = extractRequestedKbIds(body.get("kb_ids"));
        String scopedThreadId = bindThreadToUser(user.username(), body.get("thread_id"));

        return enforceRateLimit(user, exchange)
                .then(pythonAiClient.fetchAllKbs())
                .flatMapMany(allKbs -> {
                    List<Long> authorizedKbIds = RagProxyController.computeAuthorizedKbIds(allKbs, user, requestedKbIds);
                    if (authorizedKbIds.isEmpty()) {
                        // 禁止把空 kb_ids 下推给 Python 检索：空集合可能被解释为“不过滤”，
                        // 也可能因 Admin Key 失效而静默检索不到任何内容。此处 Fail-Closed 明确拒绝。
                        return Flux.error(new ResponseStatusException(
                                HttpStatus.FORBIDDEN, "当前角色无权访问所选知识库"));
                    }
                    Map<String, Object> enriched = new HashMap<>(body);
                    enriched.put("kb_ids", authorizedKbIds);
                    enriched.put("thread_id", scopedThreadId);
                    enriched.put("user_id", user.username());
                    enriched.put("allowed_departments", user.allowedDepartments());
                    enriched.put("max_security_level", user.maxSecurityLevel());
                    log.info("[AUDIT] request_id={} Agent SSE user={} role={} depts={} max_sec={} kb_ids={} thread={}",
                            requestId, user.username(), user.role(), user.allowedDepartments(),
                            user.maxSecurityLevel(), authorizedKbIds, scopedThreadId);
                    return pythonAiClient.streamAgent(enriched, user, requestId);
                });
    }

    static String bindThreadToUser(String username, Object rawThreadObj) {
        String prefix = "u:" + username + ":";
        String raw = rawThreadObj instanceof String s ? s.trim() : "";
        if (raw.isEmpty()) {
            return prefix + UUID.randomUUID().toString().replace("-", "").substring(0, 16);
        }
        if (raw.startsWith(prefix)) {
            return raw.length() <= 128 ? raw : raw.substring(0, 128);
        }
        String sanitized = raw.replaceAll("[^a-zA-Z0-9._-]", "_");
        String combined = prefix + sanitized;
        return combined.length() <= 128 ? combined : combined.substring(0, 128);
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

    private Mono<Void> enforceRateLimit(JwtService.UserPrincipal user, ServerWebExchange exchange) {
        return rateLimiter.acquire("agent", user.username()).flatMap(decision -> {
            exchange.getResponse().getHeaders().set("X-RateLimit-Remaining", String.valueOf(decision.remaining()));
            if (!decision.allowed()) {
                exchange.getResponse().getHeaders().set("Retry-After", String.valueOf(Math.max(1L, decision.retryAfterSeconds())));
                return Mono.error(new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "请求过于频繁，请稍后再试"));
            }
            return Mono.empty();
        });
    }
}
