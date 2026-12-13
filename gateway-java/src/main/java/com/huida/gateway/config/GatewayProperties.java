package com.huida.gateway.config;

import io.netty.channel.ChannelOption;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

import java.math.BigDecimal;
import java.time.Duration;

@Configuration
@ConfigurationProperties(prefix = "gateway")
public class GatewayProperties {

    private String ragEngineBaseUrl = "http://127.0.0.1:8000";
    private String adminApiKey = "";
    private String internalApiToken = "huida-internal-dev-token-change-in-prod";
    private BigDecimal refundHitlThresholdYuan = new BigDecimal("200.00");
    private JwtConfig jwt = new JwtConfig();
    private RateLimitConfig rateLimit = new RateLimitConfig();

    public String getRagEngineBaseUrl() {
        return ragEngineBaseUrl;
    }

    public void setRagEngineBaseUrl(String ragEngineBaseUrl) {
        this.ragEngineBaseUrl = ragEngineBaseUrl;
    }

    public String getAdminApiKey() {
        return adminApiKey;
    }

    public void setAdminApiKey(String adminApiKey) {
        this.adminApiKey = adminApiKey;
    }

    public String getInternalApiToken() {
        return internalApiToken;
    }

    public void setInternalApiToken(String internalApiToken) {
        this.internalApiToken = internalApiToken;
    }

    public BigDecimal getRefundHitlThresholdYuan() {
        return refundHitlThresholdYuan;
    }

    public void setRefundHitlThresholdYuan(BigDecimal refundHitlThresholdYuan) {
        this.refundHitlThresholdYuan = refundHitlThresholdYuan;
    }

    public JwtConfig getJwt() {
        return jwt;
    }

    public void setJwt(JwtConfig jwt) {
        this.jwt = jwt;
    }

    public RateLimitConfig getRateLimit() {
        return rateLimit;
    }

    public void setRateLimit(RateLimitConfig rateLimit) {
        this.rateLimit = rateLimit;
    }

    @Bean
    public WebClient ragWebClient() {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .responseTimeout(Duration.ofSeconds(180));
        ExchangeStrategies strategies = ExchangeStrategies.builder()
                .codecs(cfg -> cfg.defaultCodecs().maxInMemorySize(16 * 1024 * 1024))
                .build();
        WebClient.Builder builder = WebClient.builder()
                .baseUrl(this.ragEngineBaseUrl)
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .exchangeStrategies(strategies);
        if (this.adminApiKey != null && !this.adminApiKey.isBlank()) {
            builder.defaultHeader("X-Admin-Key", this.adminApiKey);
        }
        if (this.internalApiToken != null && !this.internalApiToken.isBlank()) {
            builder.defaultHeader("X-Internal-Token", this.internalApiToken);
        }
        return builder.build();
    }

    public static class JwtConfig {
        private String secret = "huida-enterprise-gateway-2026-hmac-sha256-secret-key-32bytes";
        private long expirationSeconds = 86400;

        public String getSecret() {
            return secret;
        }

        public void setSecret(String secret) {
            this.secret = secret;
        }

        public long getExpirationSeconds() {
            return expirationSeconds;
        }

        public void setExpirationSeconds(long expirationSeconds) {
            this.expirationSeconds = expirationSeconds;
        }
    }

    public static class RateLimitConfig {
        private boolean redisEnabled = true;
        private int requestsPerMinute = 60;
        private int burstCapacity = 20;

        public boolean isRedisEnabled() {
            return redisEnabled;
        }

        public void setRedisEnabled(boolean redisEnabled) {
            this.redisEnabled = redisEnabled;
        }

        public int getRequestsPerMinute() {
            return requestsPerMinute;
        }

        public void setRequestsPerMinute(int requestsPerMinute) {
            this.requestsPerMinute = requestsPerMinute;
        }

        public int getBurstCapacity() {
            return burstCapacity;
        }

        public void setBurstCapacity(int burstCapacity) {
            this.burstCapacity = burstCapacity;
        }
    }
}
