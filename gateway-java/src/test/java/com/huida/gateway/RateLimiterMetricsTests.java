package com.huida.gateway;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.security.RateLimiterService;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class RateLimiterMetricsTests {

    @Test
    void rejectedRequestsIncrementPrometheusCounter() {
        GatewayProperties properties = new GatewayProperties();
        properties.getRateLimit().setRedisEnabled(false);
        properties.getRateLimit().setRequestsPerMinute(1);
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        RateLimiterService limiter = new RateLimiterService(properties, (org.springframework.data.redis.core.ReactiveStringRedisTemplate) null, registry);

        assertThat(limiter.acquire("chat", "metrics-user").block().allowed()).isTrue();
        assertThat(limiter.acquire("chat", "metrics-user").block().allowed()).isFalse();

        assertThat(registry.get("huida.rate_limit.rejections").tag("route", "chat").counter().count())
                .isEqualTo(1.0);
    }
}
