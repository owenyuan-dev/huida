package com.huida.gateway.filter;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

import java.util.UUID;
import java.util.regex.Pattern;

/**
 * 全链路 X-Request-ID 追踪与防注入结构化访问日志过滤器（非阻塞 WebFilter）。
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestTraceFilter implements WebFilter {

    public static final String REQUEST_ID_HEADER = "X-Request-ID";
    public static final String REQUEST_ID_ATTR = "huida.requestId";

    private static final Pattern SAFE_REQUEST_ID = Pattern.compile("^[a-zA-Z0-9._-]{1,128}$");
    private static final Logger log = LoggerFactory.getLogger(RequestTraceFilter.class);

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        long startNs = System.nanoTime();
        String incoming = exchange.getRequest().getHeaders().getFirst(REQUEST_ID_HEADER);
        String requestId = sanitizeRequestId(incoming);

        exchange.getAttributes().put(REQUEST_ID_ATTR, requestId);
        exchange.getResponse().getHeaders().set(REQUEST_ID_HEADER, requestId);
        String rawPath = exchange.getRequest().getPath().value();
        if (rawPath != null && rawPath.startsWith("/api/")) {
            exchange.getResponse().getHeaders().set("X-API-Version", "v1");
        }

        String method = exchange.getRequest().getMethod().name();
        String path = escapeJson(rawPath);

        return chain.filter(exchange)
                .doFinally(signalType -> {
                    long durationMs = (System.nanoTime() - startNs) / 1_000_000L;
                    HttpStatusCode status = exchange.getResponse().getStatusCode();
                    int code;
                    if (status != null) {
                        code = status.value();
                    } else if (signalType == SignalType.CANCEL) {
                        code = 499;
                    } else if (signalType == SignalType.ON_ERROR) {
                        code = 500;
                    } else {
                        code = 200;
                    }
                    log.info("{\"event\":\"http_access\",\"request_id\":\"{}\",\"method\":\"{}\",\"path\":\"{}\",\"status\":{},\"duration_ms\":{}}",
                            requestId, method, path, code, durationMs);
                });
    }

    public static String sanitizeRequestId(String raw) {
        if (raw != null) {
            String trimmed = raw.trim();
            if (SAFE_REQUEST_ID.matcher(trimmed).matches()) {
                return trimmed;
            }
        }
        return UUID.randomUUID().toString();
    }

    private static String escapeJson(String value) {
        if (value == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder(value.length());
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\r' -> sb.append("\\r");
                case '\n' -> sb.append("\\n");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c >= 0x20) {
                        sb.append(c);
                    }
                }
            }
        }
        return sb.toString();
    }

    public static String resolveRequestId(ServerWebExchange exchange) {
        if (exchange == null) {
            return "";
        }
        Object attr = exchange.getAttribute(REQUEST_ID_ATTR);
        if (attr instanceof String s && !s.isBlank()) {
            return s;
        }
        return sanitizeRequestId(exchange.getRequest().getHeaders().getFirst(REQUEST_ID_HEADER));
    }
}
