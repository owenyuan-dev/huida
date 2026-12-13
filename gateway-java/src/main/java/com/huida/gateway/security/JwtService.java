package com.huida.gateway.security;

import com.huida.gateway.config.GatewayProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.List;

@Service
public class JwtService {

    private static final Logger log = LoggerFactory.getLogger(JwtService.class);
    private static final String DEFAULT_DEV_SECRET = "huida-enterprise-gateway-2026-hmac-sha256-secret-key-32bytes";

    private final SecretKey signingKey;
    private final long expirationSeconds;

    public JwtService(GatewayProperties properties) {
        String secret = properties.getJwt().getSecret();
        if (DEFAULT_DEV_SECRET.equals(secret)) {
            log.warn("Using default development JWT secret! Set GATEWAY_JWT_SECRET in production.");
        }
        this.signingKey = Keys.hmacShaKeyFor(secret.getBytes(StandardCharsets.UTF_8));
        this.expirationSeconds = properties.getJwt().getExpirationSeconds();
    }

    public String generateToken(UserPrincipal user) {
        Instant now = Instant.now();
        return Jwts.builder()
                .subject(user.username())
                .claim("role", user.role())
                .claim("departments", user.allowedDepartments())
                .claim("security_level", user.maxSecurityLevel())
                .issuedAt(Date.from(now))
                .expiration(Date.from(now.plusSeconds(expirationSeconds)))
                .signWith(signingKey)
                .compact();
    }

    @SuppressWarnings("unchecked")
    public UserPrincipal parseToken(String token) {
        Claims claims = Jwts.parser()
                .verifyWith(signingKey)
                .build()
                .parseSignedClaims(token)
                .getPayload();
        String username = claims.getSubject();
        String role = claims.get("role", String.class);
        List<String> departments = claims.get("departments", List.class);
        Integer secLevel = claims.get("security_level", Integer.class);
        int resolvedLevel = secLevel != null ? Math.max(1, Math.min(3, secLevel)) : defaultSecurityLevel(role);
        return new UserPrincipal(
                username,
                role,
                departments == null ? List.of("public", "default") : departments,
                resolvedLevel
        );
    }

    private static int defaultSecurityLevel(String role) {
        if ("ROLE_ADMIN".equals(role) || "ROLE_FINANCE".equals(role)) {
            return 3;
        }
        if ("ROLE_RD".equals(role) || "ROLE_OPS".equals(role) || "ROLE_OPS_MANAGER".equals(role)) {
            return 2;
        }
        return 1;
    }

    public record UserPrincipal(
            String username,
            String role,
            List<String> allowedDepartments,
            int maxSecurityLevel
    ) {
        public UserPrincipal(String username, String role, List<String> allowedDepartments) {
            this(username, role, allowedDepartments, defaultSecurityLevel(role));
        }

        public boolean isAdmin() {
            return "ROLE_ADMIN".equals(role) || allowedDepartments.contains("*");
        }

        public boolean canApprove() {
            return isAdmin() || "ROLE_OPS_MANAGER".equals(role) || "ROLE_FINANCE".equals(role);
        }

        public boolean canAccessDepartment(String departmentCode) {
            if (isAdmin()) {
                return true;
            }
            return departmentCode != null && allowedDepartments.contains(departmentCode);
        }
    }
}
