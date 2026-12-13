package com.huida.gateway.controller;

import com.huida.gateway.security.JwtService;
import com.huida.gateway.security.RbacUserStore;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.Map;

@RestController
@RequestMapping("/api/gateway/auth")
public class AuthController {

    private final RbacUserStore userStore;
    private final JwtService jwtService;

    public AuthController(RbacUserStore userStore, JwtService jwtService) {
        this.userStore = userStore;
        this.jwtService = jwtService;
    }

    public record LoginRequest(@NotBlank String username, @NotBlank String password) {}

    @PostMapping("/login")
    public ResponseEntity<Map<String, Object>> login(@Valid @RequestBody LoginRequest request) {
        JwtService.UserPrincipal principal = userStore.authenticate(request.username(), request.password())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "用户名或密码错误"));
        String token = jwtService.generateToken(principal);
        Map<String, Object> user = Map.of(
                "username", principal.username(),
                "role", principal.role(),
                "allowed_departments", principal.allowedDepartments(),
                "max_security_level", principal.maxSecurityLevel(),
                "can_approve", principal.canApprove()
        );
        return ResponseEntity.ok(Map.of(
                "token", token,
                "token_type", "Bearer",
                "username", principal.username(),
                "role", principal.role(),
                "allowed_departments", principal.allowedDepartments(),
                "max_security_level", principal.maxSecurityLevel(),
                "can_approve", principal.canApprove(),
                "user", user
        ));
    }

    @GetMapping("/me")
    public ResponseEntity<JwtService.UserPrincipal> me(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authHeader
    ) {
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "缺少有效的 Bearer Token");
        }
        try {
            return ResponseEntity.ok(jwtService.parseToken(authHeader.substring(7)));
        } catch (Exception ex) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Token 无效或已过期");
        }
    }
}
