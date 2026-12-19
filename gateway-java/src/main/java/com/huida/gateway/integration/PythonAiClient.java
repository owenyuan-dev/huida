package com.huida.gateway.integration;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.filter.RequestTraceFilter;
import com.huida.gateway.security.JwtService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Python 纯 AI 引擎集成客户端（Manager 层，严禁在数据库 @Transactional 内调用）。
 */
@Component
public class PythonAiClient {

    private static final Logger log = LoggerFactory.getLogger(PythonAiClient.class);
    private static final Duration RESUME_TIMEOUT = Duration.ofSeconds(10);
    private static final long KB_CACHE_TTL_MS = 15_000L;

    private final WebClient ragWebClient;
    private final GatewayProperties properties;
    private volatile List<Map<String, Object>> cachedKbs = List.of();
    private volatile long cachedKbsExpiresAtMs = 0L;

    public PythonAiClient(WebClient ragWebClient, GatewayProperties properties) {
        this.ragWebClient = ragWebClient;
        this.properties = properties;
    }

    /**
     * 拉取全量知识库元信息（15s 内存缓存，供网关计算部门权限 kb_ids 交集）。
     *
     * <p>该接口属于管理面数据：生产环境必须携带 X-Admin-Key，否则 Python 侧 401/403
     * 会导致 Agent 静默拿到空知识库列表并检索不到任何引用。鉴权失败必须显式告警。</p>
     */
    @SuppressWarnings("unchecked")
    public Mono<List<Map<String, Object>>> fetchAllKbs() {
        long now = Instant.now().toEpochMilli();
        if (now < cachedKbsExpiresAtMs && !cachedKbs.isEmpty()) {
            return Mono.just(cachedKbs);
        }
        return ragWebClient.get()
                .uri("/api/v1/kbs")
                .headers(this::applyAdminKey)
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .timeout(Duration.ofSeconds(5))
                .map(resp -> {
                    List<Map<String, Object>> items = (List<Map<String, Object>>) resp.getOrDefault("items", List.of());
                    cachedKbs = items;
                    cachedKbsExpiresAtMs = Instant.now().toEpochMilli() + KB_CACHE_TTL_MS;
                    return items;
                })
                .onErrorResume(WebClientResponseException.class, ex -> {
                    if (ex.getStatusCode().isSameCodeAs(HttpStatus.UNAUTHORIZED)
                            || ex.getStatusCode().isSameCodeAs(HttpStatus.FORBIDDEN)) {
                        log.error(
                                "KB metadata authorization rejected by AI engine status={} body={}；"
                                        + "请检查 ADMIN_API_KEY 与 Python 侧 ADMIN_API_KEY 是否一致",
                                ex.getStatusCode().value(),
                                abbreviate(ex.getResponseBodyAsString()));
                    } else {
                        log.warn("Failed to fetch KB metadata status={} err={}",
                                ex.getStatusCode().value(), ex.getClass().getSimpleName());
                    }
                    return Mono.just(List.of());
                })
                .onErrorResume(ex -> {
                    log.warn("Failed to fetch KB metadata for RBAC intersection: {}", ex.getClass().getSimpleName());
                    return Mono.just(List.of());
                });
    }

    /** 查询指定 Agent 线程的审批终态与最终恢复答复（内部签名接口）。 */
    public Mono<Map<String, Object>> getAgentThread(String threadId, JwtService.UserPrincipal user) {
        return ragWebClient.get()
                .uri("/internal/v1/agent/threads/{threadId}", threadId)
                .headers(h -> h.set("X-User-Id", user.username()))
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .timeout(RESUME_TIMEOUT);
    }

    /** 零缓冲非阻塞透传 Python LangGraph Agent SSE 流。 */
    public Flux<DataBuffer> streamAgent(
            Map<String, Object> payload,
            JwtService.UserPrincipal user,
            String requestId
    ) {
        return ragWebClient.post()
                .uri("/api/v1/agent/stream")
                .headers(h -> applyIdentityHeaders(h, user, requestId))
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_EVENT_STREAM)
                .bodyValue(payload)
                .retrieve()
                .bodyToFlux(DataBuffer.class);
    }

    /**
     * 在 Java 审批短事务提交后，非阻塞回调 Python /internal/v1/agent/resume 恢复 LangGraph 线程；
     * 若 Python 暂时不可达，降级返回 degraded=true 而不影响已落库的业务审批结果。
     */
    public Mono<Map<String, Object>> resumeAgentApproval(
            String threadId,
            String decision,
            String reviewer,
            String comment,
            String requestId
    ) {
        return resumeAgentApproval(threadId, null, decision, reviewer, comment, requestId);
    }

    public Mono<Map<String, Object>> resumeAgentApproval(
            String threadId,
            Long approvalId,
            String decision,
            String reviewer,
            String comment,
            String requestId
    ) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("thread_id", threadId != null ? threadId : "");
        body.put("decision", decision);
        body.put("reviewer", reviewer);
        body.put("comment", comment != null ? comment : "");
        if (approvalId != null) {
            body.put("approval_id", String.valueOf(approvalId));
        }

        return ragWebClient.post()
                .uri("/internal/v1/agent/resume")
                .headers(h -> {
                    if (requestId != null && !requestId.isBlank()) {
                        h.set(RequestTraceFilter.REQUEST_ID_HEADER, requestId);
                    }
                })
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(body)
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .timeout(RESUME_TIMEOUT)
                .onErrorResume(ex -> {
                    log.warn("Python /internal/v1/agent/resume degraded threadId={} requestId={} err={}",
                            threadId, requestId, ex.getClass().getSimpleName());
                    Map<String, Object> fallback = new LinkedHashMap<>();
                    fallback.put("ok", false);
                    fallback.put("resumed", false);
                    fallback.put("degraded", true);
                    fallback.put("thread_id", threadId);
                    fallback.put("message", "审批状态已落库，但 AI 会话恢复回调暂时不可用，可通过 retry-resume 补偿");
                    return Mono.just(fallback);
                });
    }

    private void applyAdminKey(HttpHeaders headers) {
        String adminKey = properties.getAdminApiKey();
        if (adminKey != null && !adminKey.isBlank()) {
            headers.set("X-Admin-Key", adminKey);
        }
    }

    private static String abbreviate(String body) {
        if (body == null) {
            return "";
        }
        String normalized = body.replaceAll("\\s+", " ").trim();
        return normalized.length() <= 200 ? normalized : normalized.substring(0, 200) + "...";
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
}
