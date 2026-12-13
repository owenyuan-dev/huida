package com.huida.gateway.biz;

import com.huida.gateway.biz.BizRepository.LockedOrderRow;
import com.huida.gateway.biz.dto.BizDtos.ApprovalTaskVO;
import com.huida.gateway.biz.dto.BizDtos.OrderDetailVO;
import com.huida.gateway.biz.dto.BizDtos.ProductInventoryVO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftReqDTO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftRespVO;
import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.exception.BizException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/**
 * 核心订单与退款悲观锁服务（单源写事务，严禁在 @Transactional 内调用外部 Python/LLM HTTP）。
 */
@Service
public class RefundService {

    private static final Set<String> REFUNDABLE_STATUSES = Set.of("paid", "shipped", "completed");

    private final BizRepository bizRepository;
    private final BigDecimal hitlThreshold;

    public RefundService(BizRepository bizRepository, GatewayProperties properties) {
        this.bizRepository = bizRepository;
        this.hitlThreshold = properties.getRefundHitlThresholdYuan() != null
                ? properties.getRefundHitlThresholdYuan()
                : new BigDecimal("200.00");
    }

    public OrderDetailVO getOrderDetail(String orderNo, List<String> allowedDepartments) {
        return bizRepository.findOrderDetail(orderNo, allowedDepartments)
                .orElseThrow(() -> new BizException(HttpStatus.NOT_FOUND, "ORDER_NOT_FOUND",
                        "未在当前部门权限范围内找到订单 " + orderNo));
    }

    public List<ProductInventoryVO> searchInventory(String keyword, List<String> allowedDepartments, int limit) {
        return bizRepository.searchInventory(keyword, allowedDepartments, limit);
    }

    public List<ApprovalTaskVO> listApprovals(List<String> allowedDepartments, String status, int limit) {
        return bizRepository.listApprovalTasks(allowedDepartments, status, limit);
    }

    /**
     * 发起退款申请（SELECT ... FOR UPDATE 悲观行锁防并发重复退款）：
     * - 金额 < threshold（默认 200 元）：锁行后直接流转至 refunded；
     * - 金额 >= threshold：锁行后流转至 refund_pending 并落盘 pending 审批单，幂等返回 approvalId。
     */
    @Transactional(rollbackFor = Exception.class)
    public RefundDraftRespVO createRefundDraft(RefundDraftReqDTO req, List<String> allowedDepartments) {
        bizRepository.applyLockTimeoutMs(3000);

        LockedOrderRow order = bizRepository.lockOrderByOrderNo(req.orderNo())
                .orElseThrow(() -> new BizException(HttpStatus.NOT_FOUND, "ORDER_NOT_FOUND",
                        "订单不存在: " + req.orderNo()));

        if (!canAccessDepartment(allowedDepartments, order.departmentCode())) {
            throw new BizException(HttpStatus.FORBIDDEN, "DEPARTMENT_FORBIDDEN",
                    "当前账号无权操作该部门订单");
        }

        if ("refunded".equals(order.status())) {
            throw new BizException(HttpStatus.CONFLICT, "ORDER_ALREADY_REFUNDED",
                    "订单已完成退款，禁止重复操作");
        }

        if ("refund_pending".equals(order.status())) {
            Optional<ApprovalTaskVO> existing = bizRepository.findPendingApprovalByOrder(order.orderNo());
            return new RefundDraftRespVO(
                    true,
                    order.orderNo(),
                    order.departmentCode(),
                    order.totalAmount(),
                    hitlThreshold,
                    "refund_pending",
                    true,
                    true,
                    existing.map(ApprovalTaskVO::id).orElse(null),
                    "该订单已存在待审批退款单，已幂等返回当前审批记录"
            );
        }

        if (!REFUNDABLE_STATUSES.contains(order.status())) {
            throw new BizException(HttpStatus.CONFLICT, "INVALID_ORDER_STATUS",
                    "当前订单状态不允许发起退款: " + order.status());
        }

        boolean requiresApproval = order.totalAmount().compareTo(hitlThreshold) >= 0;
        if (!requiresApproval) {
            bizRepository.updateOrderStatus(order.id(), "refunded", order.status(), req.reason());
            return new RefundDraftRespVO(
                    true,
                    order.orderNo(),
                    order.departmentCode(),
                    order.totalAmount(),
                    hitlThreshold,
                    "refunded",
                    false,
                    false,
                    null,
                    "小额订单退款已直接完成"
            );
        }

        bizRepository.updateOrderStatus(order.id(), "refund_pending", order.status(), req.reason());
        long approvalId = bizRepository.insertApprovalTask(
                order.departmentCode(),
                req.threadId(),
                "refund_order",
                order.orderNo(),
                order.totalAmount(),
                req.reason(),
                req.policyCitation(),
                req.requester()
        );
        return new RefundDraftRespVO(
                true,
                order.orderNo(),
                order.departmentCode(),
                order.totalAmount(),
                hitlThreshold,
                "refund_pending",
                true,
                false,
                approvalId,
                "订单金额达到人工审批阈值，已生成待审批任务"
        );
    }

    /**
     * 管理员/部门主管审批落定（毫秒级短事务，先锁 approval_tasks 再锁 orders 原子完成状态迁移，事务外再回调 Python）。
     */
    @Transactional(rollbackFor = Exception.class)
    public ApprovalTaskVO resolveApproval(
            long approvalId,
            String decision,
            String reviewer,
            List<String> allowedDepartments,
            String comment
    ) {
        bizRepository.applyLockTimeoutMs(3000);

        ApprovalTaskVO task = bizRepository.lockApprovalById(approvalId)
                .orElseThrow(() -> new BizException(HttpStatus.NOT_FOUND, "APPROVAL_NOT_FOUND",
                        "审批单不存在: " + approvalId));

        if (!canAccessDepartment(allowedDepartments, task.departmentCode())) {
            throw new BizException(HttpStatus.FORBIDDEN, "DEPARTMENT_FORBIDDEN",
                    "当前审批人无权处理该部门审批单");
        }

        if (!"pending".equals(task.status())) {
            throw new BizException(HttpStatus.CONFLICT, "APPROVAL_ALREADY_RESOLVED",
                    "该审批单已处理，当前状态: " + task.status());
        }

        if (!"refund_order".equals(task.actionType())) {
            throw new BizException(HttpStatus.CONFLICT, "UNSUPPORTED_APPROVAL_ACTION",
                    "不支持的审批动作类型: " + task.actionType());
        }

        LockedOrderRow order = bizRepository.lockOrderByOrderNo(task.targetRef())
                .orElseThrow(() -> new BizException(HttpStatus.NOT_FOUND, "ORDER_NOT_FOUND",
                        "关联订单不存在: " + task.targetRef()));

        if (!task.departmentCode().equals(order.departmentCode())) {
            throw new BizException(HttpStatus.CONFLICT, "DEPARTMENT_MISMATCH",
                    "审批单与订单归属部门不一致，拒绝执行");
        }

        if (!"refund_pending".equals(order.status())) {
            throw new BizException(HttpStatus.CONFLICT, "INVALID_ORDER_STATUS",
                    "订单状态已变更，无法执行审批操作: " + order.status());
        }

        if ("approved".equals(decision)) {
            bizRepository.updateOrderStatus(order.id(), "refunded", order.previousStatus(), task.reason());
            bizRepository.resolveApprovalTask(approvalId, "approved", reviewer, comment);
        } else if ("rejected".equals(decision)) {
            String restoredStatus = (order.previousStatus() != null && !order.previousStatus().isBlank())
                    ? order.previousStatus()
                    : "paid";
            bizRepository.updateOrderStatus(order.id(), restoredStatus, "", task.reason());
            bizRepository.resolveApprovalTask(approvalId, "rejected", reviewer, comment);
        } else {
            throw new BizException(HttpStatus.BAD_REQUEST, "INVALID_DECISION",
                    "decision 仅支持 approved 或 rejected");
        }

        return bizRepository.lockApprovalById(approvalId).orElse(task);
    }

    private static boolean canAccessDepartment(List<String> allowedDepartments, String targetDept) {
        if (allowedDepartments == null || allowedDepartments.isEmpty()) {
            return false;
        }
        return allowedDepartments.contains("*") || allowedDepartments.contains(targetDept);
    }
}
