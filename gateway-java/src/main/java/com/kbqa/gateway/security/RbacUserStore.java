package com.kbqa.gateway.security;

import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 演示用企业 RBAC 账号与部门知识库权限映射（生产环境可对接 LDAP / 企业微信 / MySQL 用户表）。
 */
@Component
public class RbacUserStore {

    public record AccountRecord(String username, String password, String role, List<String> departments) {}

    private final Map<String, AccountRecord> accounts = Map.of(
            "admin", new AccountRecord("admin", "123456", "ROLE_ADMIN", List.of("*")),
            "rd_user", new AccountRecord("rd_user", "123456", "ROLE_RD", List.of("default", "rd_dept")),
            "ops_user", new AccountRecord("ops_user", "123456", "ROLE_OPS", List.of("default", "ops_dept")),
            "guest", new AccountRecord("guest", "123456", "ROLE_GUEST", List.of("default"))
    );

    public Optional<JwtService.UserPrincipal> authenticate(String username, String password) {
        AccountRecord rec = accounts.get(username);
        if (rec == null || !rec.password().equals(password)) {
            return Optional.empty();
        }
        return Optional.of(new JwtService.UserPrincipal(rec.username(), rec.role(), rec.departments()));
    }
}
