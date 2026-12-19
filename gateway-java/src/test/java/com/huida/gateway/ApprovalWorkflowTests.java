package com.huida.gateway;

import com.huida.gateway.biz.RefundService;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftReqDTO;
import com.huida.gateway.biz.dto.BizDtos.RefundDraftRespVO;
import com.huida.gateway.integration.PythonAiClient;
import com.huida.gateway.security.JwtService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.mockito.ArgumentCaptor;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ApprovalWorkflowTests {

    @Autowired
    private WebTestClient webTestClient;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private RefundService refundService;

    @MockitoBean
    private PythonAiClient pythonAiClient;

    @Test
    void nonApproverCannotListOrResolveApprovals() {
        String staffToken = jwtService.generateToken(
                new JwtService.UserPrincipal("staff", "ROLE_STAFF", List.of("public"), 1));

        webTestClient.get()
                .uri("/api/gateway/approvals")
                .header("Authorization", "Bearer " + staffToken)
                .exchange()
                .expectStatus().isForbidden();

        webTestClient.post()
                .uri("/api/gateway/approvals/1/resolve")
                .header("Authorization", "Bearer " + staffToken)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("decision", "approved", "comment", "越权"))
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void approvalCommitsDbTransactionFirstThenResumesPythonAgent() {
        // 先为 ORD-RD-102 (269元) 创建一条大额待审批单
        RefundDraftRespVO draft = refundService.createRefundDraft(
                new RefundDraftReqDTO("ORD-RD-102", "产线备件型号买错", "th-rd-approve", "[1] 退货制度", "rd_user"),
                List.of("rd_dept")
        );
        assertThat(draft.requiresHumanApproval()).isTrue();
        Long approvalId = draft.approvalId();

        when(pythonAiClient.resumeAgentApproval(
                eq("th-rd-approve"), eq(approvalId), eq("approved"), eq("admin"), eq("审批通过"), anyString()))
                .thenReturn(Mono.just(Map.of(
                        "ok", true,
                        "resumed", true,
                        "thread_id", "th-rd-approve",
                        "final_answer", "审批已通过，退款完成"
                )));

        String adminToken = jwtService.generateToken(
                new JwtService.UserPrincipal("admin", "ROLE_ADMIN", List.of("*"), 3));

        // 1) 查询待审批列表
        webTestClient.get()
                .uri("/api/gateway/approvals?status=pending&limit=20")
                .header("Authorization", "Bearer " + adminToken)
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.items[?(@.targetRef == 'ORD-RD-102')].status").isEqualTo("pending");

        // 2) 管理员批准 → Java 先提交订单 refunded，再回调 Python resume
        webTestClient.post()
                .uri("/api/gateway/approvals/" + approvalId + "/resolve")
                .header("Authorization", "Bearer " + adminToken)
                .header("X-Request-ID", "req-approve-rd")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("decision", "approved", "comment", "审批通过"))
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.approval.status").isEqualTo("approved")
                .jsonPath("$.agent_resume.resumed").isEqualTo(true);

        assertThat(refundService.getOrderDetail("ORD-RD-102", List.of("*")).status()).isEqualTo("refunded");
        verify(pythonAiClient).resumeAgentApproval(
                "th-rd-approve", approvalId, "approved", "admin", "审批通过", "req-approve-rd");

        // 3) H5 回归：已落定审批单可通过 /retry-resume 进行幂等补偿重放
        webTestClient.post()
                .uri("/api/gateway/approvals/" + approvalId + "/retry-resume")
                .header("Authorization", "Bearer " + adminToken)
                .header("X-Request-ID", "req-retry-rd")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.approval.status").isEqualTo("approved")
                .jsonPath("$.agent_resume.ok").isEqualTo(true);
    }

    @Test
    @SuppressWarnings("unchecked")
    void agentStreamProxyFiltersKbIdsAndScopesThreadIdToCurrentUser() {
        when(pythonAiClient.fetchAllKbs()).thenReturn(Mono.just(List.of(
                Map.of("id", 1, "department_code", "public"),
                Map.of("id", 2, "department_code", "ops_dept"),
                Map.of("id", 3, "department_code", "finance_dept")
        )));
        DataBuffer buf = DefaultDataBufferFactory.sharedInstance.wrap(
                "event: done\ndata: {\"thread_id\":\"u:ops_user:th-1\"}\n\n".getBytes(StandardCharsets.UTF_8));
        when(pythonAiClient.streamAgent(any(), any(), anyString())).thenReturn(Flux.just(buf));

        String opsToken = jwtService.generateToken(
                new JwtService.UserPrincipal("ops_user", "ROLE_OPS", List.of("public", "ops_dept"), 2));

        // C1 + H2 回归：传入越权 kb_ids=[2,3] 必须被裁剪为仅 [2]，且 thread_id 自动冠以 u:ops_user:
        webTestClient.post()
                .uri("/api/gateway/agent/stream")
                .header("Authorization", "Bearer " + opsToken)
                .header("X-Request-ID", "req-agent-sse")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of(
                        "query", "查询订单 ORD-20261201-001",
                        "kb_ids", List.of(2, 3),
                        "thread_id", "th-shared"
                ))
                .exchange()
                .expectStatus().isOk()
                .expectHeader().valueEquals("X-Request-ID", "req-agent-sse")
                .expectBody(String.class)
                .value(body -> assertThat(body).contains("event: done"));

        ArgumentCaptor<Map<String, Object>> payloadCaptor = ArgumentCaptor.forClass(Map.class);
        verify(pythonAiClient).streamAgent(payloadCaptor.capture(), any(), eq("req-agent-sse"));
        Map<String, Object> sent = payloadCaptor.getValue();
        assertThat(sent.get("kb_ids")).isEqualTo(List.of(2L));
        assertThat(sent.get("thread_id")).isEqualTo("u:ops_user:th-shared");
    }

    @Test
    void agentStreamRejectsWhenAuthorizedKbIntersectionIsEmpty() {
        when(pythonAiClient.fetchAllKbs()).thenReturn(Mono.just(List.of()));

        String opsToken = jwtService.generateToken(
                new JwtService.UserPrincipal("ops_user", "ROLE_OPS", List.of("public", "ops_dept"), 2));

        webTestClient.post()
                .uri("/api/gateway/agent/stream")
                .header("Authorization", "Bearer " + opsToken)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("query", "查询知识库制度"))
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void initiatorCanPollOwnThreadButNotAnotherUsersThread() {
        when(pythonAiClient.getAgentThread(eq("u:ops_user:th-poll"), any())).thenReturn(Mono.just(Map.of(
                "ok", true,
                "thread_id", "u:ops_user:th-poll",
                "status", "completed",
                "approval_decision", "approved",
                "final_answer", "审批已通过，退款完成"
        )));

        String opsToken = jwtService.generateToken(
                new JwtService.UserPrincipal("ops_user", "ROLE_OPS", List.of("public", "ops_dept"), 2));

        webTestClient.get()
                .uri("/api/gateway/agent/threads/u:ops_user:th-poll")
                .header("Authorization", "Bearer " + opsToken)
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("completed")
                .jsonPath("$.final_answer").isEqualTo("审批已通过，退款完成");

        webTestClient.get()
                .uri("/api/gateway/agent/threads/u:rd_user:th-poll")
                .header("Authorization", "Bearer " + opsToken)
                .exchange()
                .expectStatus().isForbidden();
    }
}
