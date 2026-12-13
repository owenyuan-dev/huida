package com.huida.gateway.security;

import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 单企业私有化内部 RBAC 账号与部门/密级权限映射（生产环境可对接 LDAP / AD / 企微 / 钉钉 SSO）。
 */
@Component
public class RbacUserStore {

    public record AccountRecord(
            String username,
            String password,
            String role,
            List<String> departments,
            int maxSecurityLevel
    ) {}

    private final Map<String, AccountRecord> accounts = Map.of(
            "admin", new AccountRecord("admin", "123456", "ROLE_ADMIN", List.of("*"), 3),
            "ops_manager", new AccountRecord("ops_manager", "123456", "ROLE_OPS_MANAGER", List.of("public", "default", "ops_dept"), 2),
            "ops_user", new AccountRecord("ops_user", "123456", "ROLE_OPS", List.of("public", "default", "ops_dept"), 2),
            "rd_user", new AccountRecord("rd_user", "123456", "ROLE_RD", List.of("public", "default", "rd_dept"), 2),
            "finance_user", new AccountRecord("finance_user", "123456", "ROLE_FINANCE", List.of("public", "default", "finance_dept", "ops_dept"), 3),
            "staff", new AccountRecord("staff", "123456", "ROLE_STAFF", List.of("public", "default"), 1),
            "guest", new AccountRecord("guest", "123456", "ROLE_GUEST", List.of("public", "default"), 1)
    );

    public Optional<JwtService.UserPrincipal> authenticate(String username, String password) {
        AccountRecord rec = accounts.get(username);
        if (rec == null || !rec.password().equals(password)) {
            return Optional.empty();
        }
        return Optional.of(new JwtService.UserPrincipal(
                rec.username(),
                rec.role(),
                rec.departments(),
                rec.maxSecurityLevel()
        ));
    }
}
