package com.huida.gateway.biz;

import com.huida.gateway.biz.dto.BizDtos.ApprovalTaskVO;
import com.huida.gateway.biz.dto.BizDtos.OrderDetailVO;
import com.huida.gateway.biz.dto.BizDtos.ProductInventoryVO;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 核心业务数据访问层（Java 独占写源）：全参数化 JdbcClient + SELECT ... FOR UPDATE 悲观行锁。
 */
@Repository
public class BizRepository {

    public record LockedOrderRow(
            long id,
            String orderNo,
            String departmentCode,
            BigDecimal totalAmount,
            String status,
            String previousStatus
    ) {}

    private final JdbcClient jdbcClient;
    private final boolean postgresql;

    public BizRepository(JdbcClient jdbcClient, DataSource dataSource) {
        this.jdbcClient = jdbcClient;
        this.postgresql = detectPostgres(dataSource);
    }

    private static boolean detectPostgres(DataSource ds) {
        try (Connection conn = ds.getConnection()) {
            String product = conn.getMetaData().getDatabaseProductName();
            return product != null && product.toLowerCase().contains("postgres");
        } catch (Exception ex) {
            return true;
        }
    }

    public void applyLockTimeoutMs(int timeoutMs) {
        if (!postgresql) {
            return;
        }
        int safeMs = Math.max(500, Math.min(30_000, timeoutMs));
        jdbcClient.sql("SET LOCAL lock_timeout = '" + safeMs + "ms'").update();
    }

    public Optional<OrderDetailVO> findOrderDetail(String orderNo, List<String> allowedDepartments) {
        boolean unrestricted = isUnrestricted(allowedDepartments);
        if (!unrestricted && (allowedDepartments == null || allowedDepartments.isEmpty())) {
            return Optional.empty();
        }
        String sql = """
                SELECT o.id, o.order_no, o.department_code, o.customer_name, o.channel,
                       o.quantity, o.total_amount, o.status, o.previous_status, o.refund_reason,
                       o.created_at, p.sku_code, p.name AS product_name, p.is_restricted
                FROM orders o
                JOIN products p ON p.id = o.product_id
                WHERE o.order_no = :orderNo
                """ + (unrestricted ? "" : " AND o.department_code IN (:departments)");

        JdbcClient.StatementSpec spec = jdbcClient.sql(sql).param("orderNo", orderNo.trim());
        if (!unrestricted) {
            spec = spec.param("departments", allowedDepartments);
        }
        return spec.query((rs, rowNum) -> new OrderDetailVO(
                rs.getLong("id"),
                rs.getString("order_no"),
                rs.getString("department_code"),
                rs.getString("customer_name"),
                rs.getString("channel"),
                rs.getInt("quantity"),
                rs.getBigDecimal("total_amount"),
                rs.getString("status"),
                rs.getString("previous_status"),
                rs.getString("refund_reason"),
                toInstant(rs.getTimestamp("created_at")),
                rs.getString("sku_code"),
                rs.getString("product_name"),
                rs.getBoolean("is_restricted")
        )).optional();
    }

    public List<ProductInventoryVO> searchInventory(String keyword, List<String> allowedDepartments, int limit) {
        boolean unrestricted = isUnrestricted(allowedDepartments);
        if (!unrestricted && (allowedDepartments == null || allowedDepartments.isEmpty())) {
            return List.of();
        }
        int safeLimit = Math.max(1, Math.min(100, limit));
        String pattern = "%" + (keyword == null ? "" : keyword.trim().toLowerCase()) + "%";

        String sql = """
                SELECT id, department_code, sku_code, name, category, price, stock, is_restricted
                FROM products
                WHERE (LOWER(name) LIKE :pattern OR LOWER(sku_code) LIKE :pattern OR LOWER(category) LIKE :pattern)
                """ + (unrestricted ? "" : " AND department_code IN (:departments)") + """
                ORDER BY stock ASC
                LIMIT :limit
                """;

        JdbcClient.StatementSpec spec = jdbcClient.sql(sql)
                .param("pattern", pattern)
                .param("limit", safeLimit);
        if (!unrestricted) {
            spec = spec.param("departments", allowedDepartments);
        }
        return spec.query((rs, rowNum) -> new ProductInventoryVO(
                rs.getLong("id"),
                rs.getString("department_code"),
                rs.getString("sku_code"),
                rs.getString("name"),
                rs.getString("category"),
                rs.getBigDecimal("price"),
                rs.getInt("stock"),
                rs.getBoolean("is_restricted")
        )).list();
    }

    public Optional<LockedOrderRow> lockOrderByOrderNo(String orderNo) {
        String sql = """
                SELECT id, order_no, department_code, total_amount, status, previous_status
                FROM orders
                WHERE order_no = :orderNo
                FOR UPDATE
                """;
        return jdbcClient.sql(sql)
                .param("orderNo", orderNo.trim())
                .query((rs, rowNum) -> new LockedOrderRow(
                        rs.getLong("id"),
                        rs.getString("order_no"),
                        rs.getString("department_code"),
                        rs.getBigDecimal("total_amount"),
                        rs.getString("status"),
                        rs.getString("previous_status")
                ))
                .optional();
    }

    public void updateOrderStatus(long orderId, String newStatus, String previousStatus, String refundReason) {
        String sql = """
                UPDATE orders
                SET status = :newStatus,
                    previous_status = :previousStatus,
                    refund_reason = :refundReason,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
                """;
        jdbcClient.sql(sql)
                .param("newStatus", newStatus)
                .param("previousStatus", previousStatus != null ? previousStatus : "")
                .param("refundReason", refundReason != null ? refundReason : "")
                .param("id", orderId)
                .update();
    }

    public Optional<ApprovalTaskVO> findPendingApprovalByOrder(String orderNo) {
        String sql = """
                SELECT id, department_code, thread_id, action_type, target_ref, amount, reason,
                       policy_citation, requester, status, reviewer, review_comment, created_at, resolved_at
                FROM approval_tasks
                WHERE action_type = 'refund_order' AND target_ref = :orderNo AND status = 'pending'
                LIMIT 1
                """;
        return jdbcClient.sql(sql)
                .param("orderNo", orderNo.trim())
                .query(BizRepository::mapApprovalRow)
                .optional();
    }

    public long insertApprovalTask(
            String departmentCode,
            String threadId,
            String actionType,
            String targetRef,
            BigDecimal amount,
            String reason,
            String policyCitation,
            String requester
    ) {
        String sql = """
                INSERT INTO approval_tasks (
                    department_code, thread_id, action_type, target_ref, amount,
                    reason, policy_citation, requester, status
                )
                VALUES (
                    :departmentCode, :threadId, :actionType, :targetRef, :amount,
                    :reason, :policyCitation, :requester, 'pending'
                )
                """;
        KeyHolder keyHolder = new GeneratedKeyHolder();
        jdbcClient.sql(sql)
                .param("departmentCode", departmentCode)
                .param("threadId", threadId != null && !threadId.isBlank() ? threadId : "thread-" + targetRef)
                .param("actionType", actionType)
                .param("targetRef", targetRef)
                .param("amount", amount)
                .param("reason", reason)
                .param("policyCitation", policyCitation != null ? policyCitation : "")
                .param("requester", requester != null && !requester.isBlank() ? requester : "system")
                .update(keyHolder, "id");
        Number key = keyHolder.getKey();
        if (key != null) {
            return key.longValue();
        }
        Map<String, Object> keys = keyHolder.getKeys();
        if (keys != null && keys.get("id") instanceof Number n) {
            return n.longValue();
        }
        throw new IllegalStateException("未能获取新插入的 approval_tasks 主键 ID");
    }

    public Optional<ApprovalTaskVO> lockApprovalById(long approvalId) {
        String sql = """
                SELECT id, department_code, thread_id, action_type, target_ref, amount, reason,
                       policy_citation, requester, status, reviewer, review_comment, created_at, resolved_at
                FROM approval_tasks
                WHERE id = :id
                FOR UPDATE
                """;
        return jdbcClient.sql(sql)
                .param("id", approvalId)
                .query(BizRepository::mapApprovalRow)
                .optional();
    }

    public void resolveApprovalTask(long approvalId, String status, String reviewer, String comment) {
        String sql = """
                UPDATE approval_tasks
                SET status = :status,
                    reviewer = :reviewer,
                    review_comment = :comment,
                    resolved_at = CURRENT_TIMESTAMP
                WHERE id = :id
                """;
        jdbcClient.sql(sql)
                .param("status", status)
                .param("reviewer", reviewer)
                .param("comment", comment != null ? comment : "")
                .param("id", approvalId)
                .update();
    }

    public List<ApprovalTaskVO> listApprovalTasks(List<String> allowedDepartments, String status, int limit) {
        boolean unrestricted = isUnrestricted(allowedDepartments);
        if (!unrestricted && (allowedDepartments == null || allowedDepartments.isEmpty())) {
            return List.of();
        }
        int safeLimit = Math.max(1, Math.min(100, limit));
        boolean hasStatus = status != null && !status.isBlank();

        StringBuilder sql = new StringBuilder("""
                SELECT id, department_code, thread_id, action_type, target_ref, amount, reason,
                       policy_citation, requester, status, reviewer, review_comment, created_at, resolved_at
                FROM approval_tasks
                WHERE 1=1
                """);
        if (!unrestricted) {
            sql.append(" AND department_code IN (:departments)");
        }
        if (hasStatus) {
            sql.append(" AND status = :status");
        }
        sql.append(" ORDER BY created_at DESC LIMIT :limit");

        JdbcClient.StatementSpec spec = jdbcClient.sql(sql.toString()).param("limit", safeLimit);
        if (!unrestricted) {
            spec = spec.param("departments", allowedDepartments);
        }
        if (hasStatus) {
            spec = spec.param("status", status.trim());
        }
        return spec.query(BizRepository::mapApprovalRow).list();
    }

    private static ApprovalTaskVO mapApprovalRow(ResultSet rs, int rowNum) throws SQLException {
        return new ApprovalTaskVO(
                rs.getLong("id"),
                rs.getString("department_code"),
                rs.getString("thread_id"),
                rs.getString("action_type"),
                rs.getString("target_ref"),
                rs.getBigDecimal("amount"),
                rs.getString("reason"),
                rs.getString("policy_citation"),
                rs.getString("requester"),
                rs.getString("status"),
                rs.getString("reviewer"),
                rs.getString("review_comment"),
                toInstant(rs.getTimestamp("created_at")),
                toInstant(rs.getTimestamp("resolved_at"))
        );
    }

    private static Instant toInstant(Timestamp ts) {
        return ts == null ? null : ts.toInstant();
    }

    private static boolean isUnrestricted(List<String> allowedDepartments) {
        return allowedDepartments != null && allowedDepartments.contains("*");
    }
}
