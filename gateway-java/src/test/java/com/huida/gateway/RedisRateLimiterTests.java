package com.huida.gateway;

import com.huida.gateway.config.GatewayProperties;
import com.huida.gateway.security.RateLimiterService;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import java.time.Duration;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.when;

class RedisRateLimiterTests {

    @Test
    @SuppressWarnings("unchecked")
    void reactiveRedisLuaAllowsAndRejectsWithRetryAfter() {
        ReactiveStringRedisTemplate redis = Mockito.mock(ReactiveStringRedisTemplate.class);
        when(redis.execute(any(RedisScript.class), anyList(), anyList()))
                .thenReturn(Flux.just(List.of(1L, 19L, 0L)))
                .thenReturn(Flux.just(List.of(0L, 0L, 1500L)));

        GatewayProperties props = new GatewayProperties();
        props.getRateLimit().setRedisEnabled(true);
        props.getRateLimit().setBurstCapacity(20);
        props.getRateLimit().setRequestsPerMinute(60);

        RateLimiterService limiter = new RateLimiterService(props, redis);

        StepVerifier.create(limiter.acquire("chat", "ops_user"))
                .assertNext(decision -> {
                    assertThat(decision.allowed()).isTrue();
                    assertThat(decision.remaining()).isEqualTo(19L);
                    assertThat(decision.backend()).isEqualTo("redis_lua");
                })
                .verifyComplete();

        StepVerifier.create(limiter.acquire("chat", "ops_user"))
                .assertNext(decision -> {
                    assertThat(decision.allowed()).isFalse();
                    assertThat(decision.remaining()).isEqualTo(0L);
                    assertThat(decision.retryAfterSeconds()).isEqualTo(2L);
                    assertThat(decision.backend()).isEqualTo("redis_lua");
                })
                .verifyComplete();
    }

    @Test
    @SuppressWarnings("unchecked")
    void fallsBackToLocalLimiterWhenRedisErrorsOrTimesOut() {
        ReactiveStringRedisTemplate redis = Mockito.mock(ReactiveStringRedisTemplate.class);
        when(redis.execute(any(RedisScript.class), anyList(), anyList()))
                .thenReturn(Flux.error(new RuntimeException("Redis connection refused")))
                .thenReturn(Flux.never()); // triggers 200ms timeout

        GatewayProperties props = new GatewayProperties();
        props.getRateLimit().setRedisEnabled(true);
        props.getRateLimit().setRequestsPerMinute(2);

        RateLimiterService limiter = new RateLimiterService(props, redis);

        StepVerifier.create(limiter.acquire("agent", "rd_user"))
                .assertNext(decision -> {
                    assertThat(decision.allowed()).isTrue();
                    assertThat(decision.backend()).isEqualTo("local_fallback");
                })
                .verifyComplete();

        StepVerifier.create(limiter.acquire("agent", "rd_user"))
                .expectNextMatches(d -> d.allowed() && "local_fallback".equals(d.backend()))
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }

    @Test
    @SuppressWarnings("unchecked")
    void emptyRedisResponseFallsBackInsteadOfBypassingRateLimit() {
        ReactiveStringRedisTemplate redis = Mockito.mock(ReactiveStringRedisTemplate.class);
        when(redis.execute(any(RedisScript.class), anyList(), anyList()))
                .thenReturn(Flux.empty());

        GatewayProperties props = new GatewayProperties();
        props.getRateLimit().setRedisEnabled(true);
        props.getRateLimit().setRequestsPerMinute(1);

        RateLimiterService limiter = new RateLimiterService(props, redis);

        StepVerifier.create(limiter.acquire("chat", "staff"))
                .assertNext(d -> {
                    assertThat(d.allowed()).isTrue();
                    assertThat(d.backend()).isEqualTo("local_fallback");
                })
                .verifyComplete();

        StepVerifier.create(limiter.acquire("chat", "staff"))
                .assertNext(d -> {
                    assertThat(d.allowed()).isFalse();
                    assertThat(d.backend()).isEqualTo("local_fallback");
                })
                .verifyComplete();
    }
}
