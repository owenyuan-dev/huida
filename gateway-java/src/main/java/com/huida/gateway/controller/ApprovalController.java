package com.huida.gateway.controller;

import com.huida.gateway.biz.BizRepository;
import com.huida.gateway.biz.RefundService;
import com.huida.gateway.biz.dto.BizDtos.ApprovalResolveReqDTO;
import com.huida.gateway.biz.dto.BizDtos.ApprovalTaskVO;
import com.huida.gateway.exception.BizException;
import com.huida.gateway.filter.RequestTraceFilter;
import com.huida.gateway.integration.PythonAiClient;
import com.huida.gateway.security.JwtService;
import jakarta.validation.Valid;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 人工审批工作台控制器（资金安全优先）：
 * 1) 强校验管理员/主管审批角色与部门权限；
 * 2) 先在 boundedElastic 短事务内 FOR UPDATE 落定订单与审批单；
 * 3) 事务提交后再由非阻塞 WebClient 回调 Python /internal/v1/agent/resume 恢复 LangGraph 对话终态。
 */
@RestController
@RequestMapping("/api/gateway/approvals")
public class ApprovalController {

    private static final Logger log = LoggerFactory.getLogger(ApprovalController.class);

    private final RefundService refundService;
    private final BizRepository bizRepository;
    private final PythonAiClient pythonAiClient;
    private final JwtService jwtService;

    public ApprovalController(
            RefundService refundService,
            BizRepository bizRepository,
            PythonAiClient pythonAiClient,
            JwtService jwtService
    ) {
        this.refundService = refundService;
        this.bizRepository = bizRepository;
        this.pythonAiClient = pythonAiClient;
        this.jwtService = jwtService;
    }

    @GetMapping
    public Mono<Map<String, Object>> listApprovals(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "50") int limit
    ) {
        JwtService.UserPrincipal user = requireApprover(authHeader);
        int safeLimit = Math.max(1, Math.min(100, limit));
        return Mono.fromCallable(() -> {
            List<ApprovalTaskVO> items = refundService.listApprovals(user.allowedDepartments(), status, safeLimit);
            return Map.<String, Object>of(
                    "items", items,
                    "count", items.size(),
                    "reviewer", user.username(),
                    "role", user.role()
            );
        }).subscribeOn(Schedulers.boundedElastic());
    }

    @PostMapping("/{approvalId}/resolve")
    public Mono<Map<String, Object>> resolveApproval(
            @PathVariable long approvalId,
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            @Valid @RequestBody ApprovalResolveReqDTO req,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireApprover(authHeader);
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        // Step 1: 毫秒级短事务锁单并原子落定审批与订单状态（事务内绝不调外部 HTTP）
        Mono<ApprovalTaskVO> commitTx = Mono.fromCallable(() ->
                refundService.resolveApproval(
                        approvalId,
                        req.decision(),
                        user.username(),
                        user.allowedDepartments(),
                        req.comment()
                )
        ).subscribeOn(Schedulers.boundedElastic());

        // Step 2: 事务提交后非阻塞回调 Python 恢复 LangGraph Command(resume)
        return commitTx.flatMap(resolved -> {
            log.info("[AUDIT] request_id={} approval_resolved id={} decision={} reviewer={} target={}",
                    requestId, resolved.id(), resolved.status(), user.username(), resolved.targetRef());
            return pythonAiClient.resumeAgentApproval(
                    resolved.threadId(),
                    resolved.id(),
                    req.decision(),
                    user.username(),
                    req.comment(),
                    requestId
            ).map(resumeResp -> {
                Map<String, Object> result = new LinkedHashMap<>();
                result.put("approval", resolved);
                result.put("agent_resume", resumeResp);
                return result;
            });
        });
    }

    /**
     * 幂等补偿接口：当首次审批后 Python 回调降级（degraded=true）时，可重放恢复对应 LangGraph 线程。
     */
    @PostMapping("/{approvalId}/retry-resume")
    public Mono<Map<String, Object>> retryResume(
            @PathVariable long approvalId,
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader,
            ServerWebExchange exchange
    ) {
        JwtService.UserPrincipal user = requireApprover(authHeader);
        String requestId = RequestTraceFilter.resolveRequestId(exchange);

        return Mono.fromCallable(() -> {
            ApprovalTaskVO task = bizRepository.lockApprovalById(approvalId)
                    .orElseThrow(() -> new BizException(HttpStatus.NOT_FOUND, "APPROVAL_NOT_FOUND", "审批单不存在"));
            if (!user.canAccessDepartment(task.departmentCode())) {
                throw new BizException(HttpStatus.FORBIDDEN, "DEPARTMENT_FORBIDDEN", "无权补偿该部门审批单");
            }
            if ("pending".equals(task.status())) {
                throw new BizException(HttpStatus.CONFLICT, "APPROVAL_STILL_PENDING", "审批单尚未处理，无法补偿恢复");
            }
            return task;
        }).subscribeOn(Schedulers.boundedElastic()).flatMap(task ->
                pythonAiClient.resumeAgentApproval(
                        task.threadId(),
                        task.id(),
                        task.status(),
                        task.reviewer() != null ? task.reviewer() : user.username(),
                        task.reviewComment(),
                        requestId
                ).map(resumeResp -> {
                    Map<String, Object> result = new LinkedHashMap<>();
                    result.put("approval", task);
                    result.put("agent_resume", resumeResp);
                    return result;
                })
        );
    }

    private JwtService.UserPrincipal requireApprover(String authHeader) {
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "未登录或缺少 Bearer Token");
        }
        JwtService.UserPrincipal user;
        try {
            user = jwtService.parseToken(authHeader.substring(7));
        } catch (Exception ex) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "无效的访问令牌");
        }
        if (!user.canApprove()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "当前角色无审批权限");
        }
        return user;
    }
}
