package com.huida.gateway.security;

import com.huida.gateway.config.GatewayProperties;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 单企业私有化内部 RBAC 账号与部门/密级权限映射（生产环境可对接 LDAP / AD / 企微 / 钉钉 SSO）。
 *
 * <p>内置账号仅用于开发/演示。APP_ENV=production 时无条件关闭，避免默认口令进入生产。</p>
 */
@Component
public class RbacUserStore {

    private static final Logger log = LoggerFactory.getLogger(RbacUserStore.class);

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

    private final boolean demoAccountsEnabled;

    public RbacUserStore(GatewayProperties properties) {
        // 生产环境硬门禁：即使显式打开开关也不允许演示账号，杜绝默认口令进入生产。
        this.demoAccountsEnabled = !properties.isProduction() && properties.isDemoAccountsEnabled();
        if (properties.isProduction()) {
            log.warn("APP_ENV=production：内置演示账号已强制禁用，请接入企业 SSO/LDAP。");
        } else if (!demoAccountsEnabled) {
            log.info("GATEWAY_DEMO_ACCOUNTS_ENABLED=false：内置演示账号已禁用。");
        }
    }

    public Optional<JwtService.UserPrincipal> authenticate(String username, String password) {
        if (!demoAccountsEnabled) {
            return Optional.empty();
        }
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
