package com.kbqa.gateway.security;

import com.kbqa.gateway.config.GatewayProperties;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Deque;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedDeque;

/**
 * 按用户维度的滑动时间窗限流器（防止高频恶意调用穿透至云端大模型 API）。
 */
@Service
public class RateLimiterService {

    private final int maxRequestsPerMinute;
    private final ConcurrentHashMap<String, Deque<Long>> windows = new ConcurrentHashMap<>();

    public RateLimiterService(GatewayProperties properties) {
        this.maxRequestsPerMinute = Math.max(1, properties.getRateLimit().getRequestsPerMinute());
    }

    public boolean tryAcquire(String userKey) {
        long nowMs = Instant.now().toEpochMilli();
        long cutoff = nowMs - 60_000L;
        if (windows.size() > 1024) {
            windows.entrySet().removeIf(entry -> {
                Deque<Long> q = entry.getValue();
                synchronized (q) {
                    Long last = q.peekLast();
                    return last == null || last < cutoff;
                }
            });
        }
        Deque<Long> timestamps = windows.computeIfAbsent(userKey, k -> new ConcurrentLinkedDeque<>());
        synchronized (timestamps) {
            while (!timestamps.isEmpty() && timestamps.peekFirst() < cutoff) {
                timestamps.pollFirst();
            }
            if (timestamps.size() >= maxRequestsPerMinute) {
                return false;
            }
            timestamps.addLast(nowMs);
            return true;
        }
    }
}
