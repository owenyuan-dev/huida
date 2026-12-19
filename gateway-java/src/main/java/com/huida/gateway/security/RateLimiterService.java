package com.huida.gateway.security;

import com.huida.gateway.config.GatewayProperties;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.time.Instant;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedDeque;

/**
 * 分布式原子令牌桶限流器（优先走 Reactive Redis Lua，超时/不可用时自动降级本地有界滑动窗，零 .block()）。
 */
@Service
public class RateLimiterService {

    private static final Logger log = LoggerFactory.getLogger(RateLimiterService.class);
    private static final Duration REDIS_OP_TIMEOUT = Duration.ofMillis(200);

    public record RateLimitDecision(boolean allowed, long remaining, long retryAfterSeconds, String backend) {}

    private final int maxRequestsPerMinute;
    private final int burstCapacity;
    private final boolean redisEnabled;
    private final ReactiveStringRedisTemplate redisTemplate;
    private final DefaultRedisScript<List> tokenBucketScript;
    private final ConcurrentHashMap<String, Deque<Long>> fallbackWindows = new ConcurrentHashMap<>();
    private final MeterRegistry meterRegistry;

    @Autowired
    public RateLimiterService(
            GatewayProperties properties,
            ObjectProvider<ReactiveStringRedisTemplate> redisTemplateProvider,
            MeterRegistry meterRegistry
    ) {
        this(properties, redisTemplateProvider != null ? redisTemplateProvider.getIfAvailable() : null, meterRegistry);
    }

    public RateLimiterService(GatewayProperties properties) {
        this(properties, (ReactiveStringRedisTemplate) null, null);
    }

    public RateLimiterService(GatewayProperties properties, ReactiveStringRedisTemplate redisTemplate) {
        this(properties, redisTemplate, null);
    }

    public RateLimiterService(
            GatewayProperties properties,
            ReactiveStringRedisTemplate redisTemplate,
            MeterRegistry meterRegistry
    ) {
        this.maxRequestsPerMinute = Math.max(1, properties.getRateLimit().getRequestsPerMinute());
        this.burstCapacity = Math.max(1, properties.getRateLimit().getBurstCapacity());
        this.redisEnabled = properties.getRateLimit().isRedisEnabled();
        this.redisTemplate = redisTemplate;
        this.meterRegistry = meterRegistry;

        DefaultRedisScript<List> script = new DefaultRedisScript<>();
        script.setLocation(new ClassPathResource("lua/token_bucket.lua"));
        script.setResultType(List.class);
        this.tokenBucketScript = script;
    }

    /**
     * 非阻塞响应式限流入口：按 huida:rl:{routeGroup}:{subject} 维度执行 Redis Lua 令牌桶扣减。
     */
    public Mono<RateLimitDecision> acquire(String routeGroup, String subject) {
        String safeGroup = (routeGroup == null || routeGroup.isBlank()) ? "default" : routeGroup;
        String safeSubject = (subject == null || subject.isBlank()) ? "anonymous" : subject;

        if (!redisEnabled || redisTemplate == null) {
            return withMetrics(Mono.fromSupplier(() -> acquireLocal(safeGroup + ":" + safeSubject)), safeGroup);
        }

        Mono<RateLimitDecision> redisDecision = Mono.defer(() -> {
            String redisKey = "huida:rl:" + safeGroup + ":" + safeSubject;
            double refillPerSec = maxRequestsPerMinute / 60.0d;
            long ttlMs = Math.max(60_000L, (long) Math.ceil((burstCapacity / Math.max(refillPerSec, 0.01d)) * 2000.0d));

            return redisTemplate.execute(
                            tokenBucketScript,
                            List.of(redisKey),
                            List.of(
                                    String.valueOf(burstCapacity),
                                    String.valueOf(refillPerSec),
                                    "1",
                                    String.valueOf(ttlMs)
                            )
                    )
                    .next()
                    .timeout(REDIS_OP_TIMEOUT)
                    .map(this::parseLuaResult)
                    .switchIfEmpty(Mono.fromSupplier(() -> acquireLocal(safeGroup + ":" + safeSubject)))
                    .onErrorResume(ex -> {
                        log.warn("Redis token bucket unavailable ({}); falling back to local limiter for key={}",
                                ex.getClass().getSimpleName(), redisKey);
                        return Mono.just(acquireLocal(safeGroup + ":" + safeSubject));
                    });
        });
        return withMetrics(redisDecision, safeGroup);
    }

    private Mono<RateLimitDecision> withMetrics(Mono<RateLimitDecision> decision, String routeGroup) {
        return decision.doOnNext(result -> {
            if (!result.allowed() && meterRegistry != null) {
                meterRegistry.counter("huida.rate_limit.rejections", "route", routeGroup).increment();
            }
        });
    }

    /** 兼容既有同步单测入口（仅内存滑动窗）。 */
    public boolean tryAcquire(String userKey) {
        return acquireLocal(userKey).allowed();
    }

    private RateLimitDecision parseLuaResult(List<?> raw) {
        if (raw == null || raw.size() < 3) {
            return new RateLimitDecision(true, burstCapacity, 0, "redis_lua");
        }
        long allowed = toLong(raw.get(0));
        long remaining = Math.max(0L, toLong(raw.get(1)));
        long retryAfterMs = Math.max(0L, toLong(raw.get(2)));
        long retryAfterSec = retryAfterMs > 0 ? Math.max(1L, (retryAfterMs + 999L) / 1000L) : 0L;
        return new RateLimitDecision(allowed == 1L, remaining, retryAfterSec, "redis_lua");
    }

    private static long toLong(Object val) {
        if (val instanceof Number n) {
            return n.longValue();
        }
        try {
            return Long.parseLong(String.valueOf(val));
        } catch (NumberFormatException ex) {
            return 0L;
        }
    }

    private RateLimitDecision acquireLocal(String userKey) {
        long nowMs = Instant.now().toEpochMilli();
        long cutoff = nowMs - 60_000L;
        if (fallbackWindows.size() > 1024) {
            fallbackWindows.entrySet().removeIf(entry -> {
                Deque<Long> q = entry.getValue();
                synchronized (q) {
                    Long last = q.peekLast();
                    return last == null || last < cutoff;
                }
            });
        }
        Deque<Long> timestamps = fallbackWindows.computeIfAbsent(userKey, k -> new ConcurrentLinkedDeque<>());
        synchronized (timestamps) {
            while (!timestamps.isEmpty() && timestamps.peekFirst() < cutoff) {
                timestamps.pollFirst();
            }
            if (timestamps.size() >= maxRequestsPerMinute) {
                Long oldest = timestamps.peekFirst();
                long retryMs = oldest == null ? 1000L : Math.max(1000L, (oldest + 60_000L) - nowMs);
                return new RateLimitDecision(false, 0, (retryMs + 999L) / 1000L, "local_fallback");
            }
            timestamps.addLast(nowMs);
            return new RateLimitDecision(true, Math.max(0, maxRequestsPerMinute - timestamps.size()), 0, "local_fallback");
        }
    }
}
