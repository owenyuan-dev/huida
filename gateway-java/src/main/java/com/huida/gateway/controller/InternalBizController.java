package com.huida.gateway.controller;

import com.huida.gateway.biz.RefundService;
import com.huida.gateway.biz.dto.BizDtos.OrderDetailVO;
import com.huida.gateway.biz.dto.BizDtos.ProductInventoryVO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftReqDTO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftRespVO;
import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.exception.BizException;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

/**
 * 内部签名业务接口（供 MCP Server / Python AI 引擎回调，禁止公网暴露；阻塞 JDBC 全量调度至 boundedElastic）。
 */
@RestController
@RequestMapping("/internal/v1")
public class InternalBizController {

    public static final String INTERNAL_TOKEN_HEADER = "X-Internal-Token";
    public static final String ALLOWED_DEPTS_HEADER = "X-Allowed-Departments";

    private final RefundService refundService;
    private final GatewayProperties properties;

    public InternalBizController(RefundService refundService, GatewayProperties properties) {
        this.refundService = refundService;
        this.properties = properties;
    }

    @GetMapping("/orders/{orderNo}")
    public Mono<Map<String, Object>> getOrderDetail(
            @PathVariable String orderNo,
            @RequestHeader(value = INTERNAL_TOKEN_HEADER, required = false) String internalToken,
            @RequestHeader(value = ALLOWED_DEPTS_HEADER, required = false) String allowedDeptsHeader
    ) {
        verifyInternalToken(internalToken);
        List<String> depts = parseDepartments(allowedDeptsHeader);
        return Mono.fromCallable(() -> {
            OrderDetailVO detail = refundService.getOrderDetail(orderNo, depts);
            return Map.<String, Object>of("found", true, "order", detail);
        }).subscribeOn(Schedulers.boundedElastic());
    }

    @GetMapping("/products/inventory")
    public Mono<Map<String, Object>> searchInventory(
            @RequestParam(defaultValue = "") String keyword,
            @RequestParam(defaultValue = "20") int limit,
            @RequestHeader(value = INTERNAL_TOKEN_HEADER, required = false) String internalToken,
            @RequestHeader(value = ALLOWED_DEPTS_HEADER, required = false) String allowedDeptsHeader
    ) {
        verifyInternalToken(internalToken);
        List<String> depts = parseDepartments(allowedDeptsHeader);
        int safeLimit = Math.max(1, Math.min(100, limit));
        return Mono.fromCallable(() -> {
            List<ProductInventoryVO> items = refundService.searchInventory(keyword, depts, safeLimit);
            return Map.<String, Object>of("items", items, "count", items.size());
        }).subscribeOn(Schedulers.boundedElastic());
    }

    @PostMapping("/refunds/draft")
    public Mono<RefundDraftRespVO> createRefundDraft(
            @Valid @RequestBody RefundDraftReqDTO request,
            @RequestHeader(value = INTERNAL_TOKEN_HEADER, required = false) String internalToken,
            @RequestHeader(value = ALLOWED_DEPTS_HEADER, required = false) String allowedDeptsHeader
    ) {
        verifyInternalToken(internalToken);
        List<String> depts = parseDepartments(allowedDeptsHeader);
        return Mono.fromCallable(() -> refundService.createRefundDraft(request, depts))
                .subscribeOn(Schedulers.boundedElastic());
    }

    private void verifyInternalToken(String candidate) {
        String expected = properties.getInternalApiToken();
        if (expected == null || expected.isBlank()) {
            throw new BizException(HttpStatus.SERVICE_UNAVAILABLE, "INTERNAL_TOKEN_NOT_CONFIGURED",
                    "内部服务签名未配置，已拒绝访问");
        }
        if (candidate == null || !MessageDigest.isEqual(
                candidate.getBytes(StandardCharsets.UTF_8),
                expected.getBytes(StandardCharsets.UTF_8))) {
            throw new BizException(HttpStatus.UNAUTHORIZED, "INVALID_INTERNAL_TOKEN", "缺少或无效的内部服务签名令牌");
        }
    }

    private static List<String> parseDepartments(String raw) {
        if (raw == null || raw.isBlank()) {
            return List.of("public");
        }
        return Arrays.stream(raw.split(","))
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();
    }
}
