package com.huida.gateway.controller;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.filter.RequestTraceFilter;
import com.huida.gateway.security.JwtService;
import com.huida.gateway.security.RateLimiterService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.util.Set;
import java.util.regex.Pattern;

/**
 * 管理端 BFF：浏览器只持有网关注发的 JWT，Admin Key 仅由网关服务端注入 Python。
 * 仅开放知识库、文档、线索、评测、缓存与调试白名单路径，避免成为任意上游代理。
 */
@RestController
@RequestMapping("/api/gateway/admin")
public class AdminProxyController {

    private static final Logger log = LoggerFactory.getLogger(AdminProxyController.class);
    private static final String ADMIN_PREFIX = "/api/gateway/admin";
    private static final Set<String> ADMIN_ROLES = Set.of("ROLE_ADMIN", "ROLE_OPS_MANAGER");
    private static final Pattern ADMIN_PATH = Pattern.compile(
            "^/(kbs|documents|contact|logs|optimization|eval|cache|debug)(/.*)?$"
    );
    private static final Pattern FEEDBACK_PATH = Pattern.compile("^/logs/\\d+/feedback$");

    private final WebClient ragWebClient;
    private final JwtService jwtService;
    private final RateLimiterService rateLimiter;
    private final GatewayProperties properties;

    public AdminProxyController(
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

    @RequestMapping("/**")
    public Mono<ResponseEntity<byte[]>> proxy(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireUser(authHeader);
        String suffix = exchange.getRequest().getPath().value().substring(ADMIN_PREFIX.length());
        if (!ADMIN_PATH.matcher(suffix).matches()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "管理代理路径不存在");
        }
        boolean feedback = FEEDBACK_PATH.matcher(suffix).matches();
        if (!feedback && !ADMIN_ROLES.contains(user.role())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "仅管理员或运营主管可访问管理接口");
        }

        HttpMethod method = exchange.getRequest().getMethod();
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        return rateLimiter.acquire("admin", user.username())
                .flatMap(decision -> {
                    if (!decision.allowed()) {
                        throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "请求过于频繁，请稍后再试");
                    }
                    WebClient.RequestBodySpec spec = ragWebClient.method(method)
                            .uri(uriBuilder -> uriBuilder
                                    .path("/api/v1" + suffix)
                                    .queryParams(exchange.getRequest().getQueryParams())
                                    .build())
                            .headers(headers -> {
                                copyHeader(exchange, headers, HttpHeaders.CONTENT_TYPE);
                                copyHeader(exchange, headers, HttpHeaders.ACCEPT);
                                headers.set(RequestTraceFilter.REQUEST_ID_HEADER, requestId);
                                headers.set("X-User-Id", user.username());
                                headers.set("X-User-Role", user.role());
                                headers.set("X-Allowed-Departments", String.join(",", user.allowedDepartments()));
                                headers.set("X-Max-Security-Level", String.valueOf(user.maxSecurityLevel()));
                                String adminKey = properties.getAdminApiKey();
                                if (adminKey != null && !adminKey.isBlank()) {
                                    headers.set("X-Admin-Key", adminKey);
                                }
                            });
                    WebClient.RequestHeadersSpec<?> requestSpec = spec;
                    if (method == HttpMethod.POST || method == HttpMethod.PUT || method == HttpMethod.PATCH) {
                        requestSpec = spec.body(BodyInserters.fromDataBuffers(exchange.getRequest().getBody()));
                    }
                    log.info("[AUDIT] request_id={} admin_proxy user={} role={} method={} path={}",
                            requestId, user.username(), user.role(), method, suffix);
                    return requestSpec.exchangeToMono(response -> {
                        HttpHeaders responseHeaders = new HttpHeaders();
                        copyResponseHeaders(response.headers().asHttpHeaders(), responseHeaders);
                        return response.bodyToMono(byte[].class)
                                .defaultIfEmpty(new byte[0])
                                .map(body -> ResponseEntity.status(response.statusCode())
                                        .headers(responseHeaders)
                                        .body(body));
                    });
                });
    }

    private static void copyHeader(ServerWebExchange exchange, HttpHeaders target, String name) {
        String value = exchange.getRequest().getHeaders().getFirst(name);
        if (value != null && !value.isBlank()) {
            target.set(name, value);
        }
    }

    private static void copyResponseHeaders(HttpHeaders source, HttpHeaders target) {
        for (String name : new String[]{HttpHeaders.CONTENT_TYPE, HttpHeaders.CONTENT_DISPOSITION}) {
            String value = source.getFirst(name);
            if (value != null) target.set(name, value);
        }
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
}
