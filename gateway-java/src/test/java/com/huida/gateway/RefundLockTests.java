package com.huida.gateway;

import com.huida.gateway.biz.RefundService;
import com.huida.gateway.biz.dto.BizDtos.ApprovalTaskVO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftReqDTO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftRespVO;
import com.huida.gateway.exception.BizException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class RefundLockTests {

    @Autowired
    private RefundService refundService;

    @Autowired
    private WebTestClient webTestClient;

    @Test
    void smallOrderRefundsDirectlyAndBlocksSecondRefund() {
        var req = new RefundDraftReqDTO("ORD-SMALL-001", "包装破损", "t-1", "", "ops_user");
        RefundDraftRespVO resp = refundService.createRefundDraft(req, List.of("public", "ops_dept"));

        assertThat(resp.ok()).isTrue();
        assertThat(resp.requiresHumanApproval()).isFalse();
        assertThat(resp.orderStatus()).isEqualTo("refunded");
        assertThat(resp.approvalId()).isNull();

        assertThatThrownBy(() -> refundService.createRefundDraft(req, List.of("public", "ops_dept")))
                .isInstanceOf(BizException.class)
                .hasMessageContaining("已完成退款");
    }

    @Test
    void concurrentSmallOrderRefundAllowsExactlyOneSuccess() throws Exception {
        int threads = 8;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger succeeded = new AtomicInteger(0);
        AtomicInteger rejected = new AtomicInteger(0);

        List<Future<?>> futures = new ArrayList<>();
        for (int i = 0; i < threads; i++) {
            final int idx = i;
            futures.add(pool.submit(() -> {
                ready.countDown();
                try {
                    start.await(5, TimeUnit.SECONDS);
                    var req = new RefundDraftReqDTO("ORD-SMALL-RACE", "并发退款-" + idx, "t-race", "", "ops_user");
                    refundService.createRefundDraft(req, List.of("ops_dept"));
                    succeeded.incrementAndGet();
                } catch (BizException ex) {
                    if ("ORDER_ALREADY_REFUNDED".equals(ex.getCode())) {
                        rejected.incrementAndGet();
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }));
        }
        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();
        for (Future<?> f : futures) {
            f.get(10, TimeUnit.SECONDS);
        }
        pool.shutdownNow();

        assertThat(succeeded.get()).isEqualTo(1);
        assertThat(rejected.get()).isEqualTo(threads - 1);
    }

    @Test
    void largeOrderRequiresHitlApprovalAndSupportsApproveAndReject() {
        var req = new RefundDraftReqDTO("ORD-LARGE-001", "客户买错申请退货", "thread-large-1", "[1] 售后制度第3条", "ops_user");
        RefundDraftRespVO first = refundService.createRefundDraft(req, List.of("ops_dept"));
        assertThat(first.requiresHumanApproval()).isTrue();
        assertThat(first.orderStatus()).isEqualTo("refund_pending");
        assertThat(first.approvalId()).isNotNull();
        assertThat(first.idempotentHit()).isFalse();

        // 幂等重放：再次发起草稿不创建第二条审批单，而是返回同一 approvalId
        RefundDraftRespVO replay = refundService.createRefundDraft(req, List.of("ops_dept"));
        assertThat(replay.idempotentHit()).isTrue();
        assertThat(replay.approvalId()).isEqualTo(first.approvalId());

        // 跨部门越权审批必须拦截
        assertThatThrownBy(() -> refundService.resolveApproval(
                first.approvalId(), "approved", "rd_user", List.of("rd_dept"), "越权审批"))
                .isInstanceOf(BizException.class)
                .hasMessageContaining("无权处理");

        // 有权主管批准后订单转为 refunded，审批单转为 approved
        ApprovalTaskVO resolved = refundService.resolveApproval(
                first.approvalId(), "approved", "ops_manager", List.of("ops_dept"), "符合7天无理由退货");
        assertThat(resolved.status()).isEqualTo("approved");
        assertThat(refundService.getOrderDetail("ORD-LARGE-001", List.of("ops_dept")).status()).isEqualTo("refunded");

        // 重复审批必须拒绝
        assertThatThrownBy(() -> refundService.resolveApproval(
                first.approvalId(), "approved", "ops_manager", List.of("ops_dept"), "重复提交"))
                .isInstanceOf(BizException.class)
                .hasMessageContaining("已处理");

        // 驳回场景：应恢复原状态 shipped
        var rejectReq = new RefundDraftReqDTO("ORD-LARGE-REJECT", "超过时效", "thread-reject-1", "", "ops_user");
        RefundDraftRespVO pending = refundService.createRefundDraft(rejectReq, List.of("ops_dept"));
        ApprovalTaskVO rejected = refundService.resolveApproval(
                pending.approvalId(), "rejected", "ops_manager", List.of("ops_dept"), "不符合退款条件");
        assertThat(rejected.status()).isEqualTo("rejected");
        assertThat(refundService.getOrderDetail("ORD-LARGE-REJECT", List.of("ops_dept")).status()).isEqualTo("shipped");
    }

    @Test
    void internalApiEnforcesSignatureAndDepartmentScope() {
        // 缺少内部令牌 → 401 + 统一脱敏错误信封 + X-Request-ID
        webTestClient.get()
                .uri("/internal/v1/orders/ORD-RD-102")
                .header("X-Request-ID", "req-test-401")
                .exchange()
                .expectStatus().isUnauthorized()
                .expectHeader().valueEquals("X-Request-ID", "req-test-401")
                .expectBody()
                .jsonPath("$.code").isEqualTo("INVALID_INTERNAL_TOKEN")
                .jsonPath("$.traceId").isEqualTo("req-test-401");

        // 带合法内部令牌但跨部门查询 → 404 隔离不可见
        webTestClient.get()
                .uri("/internal/v1/orders/ORD-RD-102")
                .header("X-Internal-Token", "test-internal-secret-token")
                .header("X-Allowed-Departments", "ops_dept")
                .exchange()
                .expectStatus().isNotFound();

        // 合法部门查询 → 200 返回订单详情且 ID 为字符串
        webTestClient.get()
                .uri("/internal/v1/orders/ORD-RD-102")
                .header("X-Internal-Token", "test-internal-secret-token")
                .header("X-Allowed-Departments", "rd_dept")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.found").isEqualTo(true)
                .jsonPath("$.order.orderNo").isEqualTo("ORD-RD-102")
                .jsonPath("$.order.id").isEqualTo("5");

        // 库存查询接口
        webTestClient.get()
                .uri("/internal/v1/products/inventory?keyword=芯片")
                .header("X-Internal-Token", "test-internal-secret-token")
                .header("X-Allowed-Departments", "rd_dept")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.count").isEqualTo(1)
                .jsonPath("$.items[0].skuCode").isEqualTo("HD-RD-102");

        // 内部退款草稿参数校验（空原因 → 400 VALIDATION_ERROR）
        webTestClient.post()
                .uri("/internal/v1/refunds/draft")
                .header("X-Internal-Token", "test-internal-secret-token")
                .header("X-Allowed-Departments", "rd_dept")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("orderNo", "ORD-RD-102", "reason", ""))
                .exchange()
                .expectStatus().isBadRequest()
                .expectBody()
                .jsonPath("$.code").isEqualTo("VALIDATION_ERROR");
    }
}
