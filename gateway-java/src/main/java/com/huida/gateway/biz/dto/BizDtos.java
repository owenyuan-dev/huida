package com.huida.gateway.biz.dto;

import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * 核心业务 DTO / VO 定义：严格隔离数据库表结构，Long 主键字符串序列化防前端精度丢失，金额全程 BigDecimal。
 */
public final class BizDtos {

    private BizDtos() {}

    public record OrderDetailVO(
            @JsonSerialize(using = ToStringSerializer.class) Long id,
            String orderNo,
            String departmentCode,
            String customerName,
            String channel,
            int quantity,
            BigDecimal totalAmount,
            String status,
            String previousStatus,
            String refundReason,
            Instant createdAt,
            String skuCode,
            String productName,
            boolean restricted
    ) {}

    public record ProductInventoryVO(
            @JsonSerialize(using = ToStringSerializer.class) Long id,
            String departmentCode,
            String skuCode,
            String name,
            String category,
            BigDecimal price,
            int stock,
            boolean restricted
    ) {}

    public record RefundDraftReqDTO(
            @NotBlank(message = "订单号不能为空") @Size(max = 40) String orderNo,
            @NotBlank(message = "退款原因不能为空") @Size(max = 500) String reason,
            @Size(max = 128) String threadId,
            @Size(max = 2000) String policyCitation,
            @Size(max = 64) String requester
    ) {}

    public record RefundDraftRespVO(
            boolean ok,
            String orderNo,
            String departmentCode,
            BigDecimal amount,
            BigDecimal threshold,
            String orderStatus,
            boolean requiresHumanApproval,
            boolean idempotentHit,
            @JsonSerialize(using = ToStringSerializer.class) Long approvalId,
            String message
    ) {}

    public record ApprovalTaskVO(
            @JsonSerialize(using = ToStringSerializer.class) Long id,
            String departmentCode,
            String threadId,
            String actionType,
            String targetRef,
            BigDecimal amount,
            String reason,
            String policyCitation,
            String requester,
            String status,
            String reviewer,
            String reviewComment,
            Instant createdAt,
            Instant resolvedAt
    ) {}

    public record ApprovalResolveReqDTO(
            @NotBlank @Pattern(regexp = "approved|rejected", message = "decision 仅允许 approved 或 rejected")
            String decision,
            @Size(max = 500) String comment
    ) {}
}
