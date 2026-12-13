package com.huida.gateway.exception;

import com.huida.gateway.filter.RequestTraceFilter;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.PessimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.support.WebExchangeBindException;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 全局统一脱敏错误信封：返回 {code, message, data, traceId}，严禁泄露内部 SQL 或异常堆栈。
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(BizException.class)
    public ResponseEntity<Map<String, Object>> handleBizException(BizException ex, ServerWebExchange exchange) {
        return build(ex.getStatus().value(), ex.getCode(), ex.getMessage(), exchange);
    }

    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<Map<String, Object>> handleResponseStatus(ResponseStatusException ex, ServerWebExchange exchange) {
        String msg = ex.getReason() != null ? ex.getReason() : "请求处理失败";
        return build(ex.getStatusCode().value(), "HTTP_" + ex.getStatusCode().value(), msg, exchange);
    }

    @ExceptionHandler(WebExchangeBindException.class)
    public ResponseEntity<Map<String, Object>> handleValidation(WebExchangeBindException ex, ServerWebExchange exchange) {
        String detail = ex.getFieldErrors().stream()
                .map(fe -> fe.getField() + ": " + fe.getDefaultMessage())
                .collect(Collectors.joining("; "));
        return build(HttpStatus.BAD_REQUEST.value(), "VALIDATION_ERROR", detail.isBlank() ? "参数校验失败" : detail, exchange);
    }

    @ExceptionHandler({CannotAcquireLockException.class, PessimisticLockingFailureException.class})
    public ResponseEntity<Map<String, Object>> handleLockConflict(Exception ex, ServerWebExchange exchange) {
        return build(HttpStatus.CONFLICT.value(), "LOCK_CONFLICT", "目标记录正在处理中，请稍后重试", exchange);
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<Map<String, Object>> handleDataConflict(DataIntegrityViolationException ex, ServerWebExchange exchange) {
        return build(HttpStatus.CONFLICT.value(), "DATA_CONFLICT", "记录已存在或状态冲突，请刷新后重试", exchange);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> handleUnexpected(Exception ex, ServerWebExchange exchange) {
        String traceId = RequestTraceFilter.resolveRequestId(exchange);
        log.error("Unhandled gateway exception traceId={}", traceId, ex);
        return build(HttpStatus.INTERNAL_SERVER_ERROR.value(), "INTERNAL_ERROR", "服务内部异常，请稍后重试", exchange);
    }

    private ResponseEntity<Map<String, Object>> build(int status, String code, String message, ServerWebExchange exchange) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("code", code);
        body.put("message", message);
        body.put("data", null);
        body.put("traceId", RequestTraceFilter.resolveRequestId(exchange));
        return ResponseEntity.status(status).body(body);
    }
}
