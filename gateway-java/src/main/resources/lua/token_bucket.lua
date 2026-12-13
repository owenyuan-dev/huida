-- Atomic token bucket rate limiter (Redis Lua using Redis server clock to prevent multi-node skew)
-- KEYS[1]: rate limit hash key, e.g. huida:rl:chat:ops_user
-- ARGV[1]: capacity (max burst tokens)
-- ARGV[2]: refill_per_sec (tokens per second)
-- ARGV[3]: requested (tokens to consume, usually 1)
-- ARGV[4]: ttl_ms (key expiration milliseconds)

local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_per_sec = tonumber(ARGV[2])
local requested = tonumber(ARGV[3])
local ttl_ms = tonumber(ARGV[4])

local server_time = redis.call("TIME")
local now_ms = tonumber(server_time[1]) * 1000 + math.floor(tonumber(server_time[2]) / 1000)

local data = redis.call("HMGET", key, "tokens", "ts")
local tokens = tonumber(data[1])
local last_ts = tonumber(data[2])

if tokens == nil or last_ts == nil then
  tokens = capacity
  last_ts = now_ms
elseif now_ms > last_ts then
  local elapsed_ms = now_ms - last_ts
  local added = (elapsed_ms / 1000.0) * refill_per_sec
  tokens = math.min(capacity, tokens + added)
  last_ts = now_ms
end

local allowed = 0
local retry_after_ms = 0

if tokens >= requested then
  allowed = 1
  tokens = tokens - requested
else
  allowed = 0
  local deficit = requested - tokens
  if refill_per_sec > 0 then
    retry_after_ms = math.ceil((deficit / refill_per_sec) * 1000.0)
  else
    retry_after_ms = 1000
  end
end

redis.call("HSET", key, "tokens", tostring(tokens), "ts", tostring(last_ts))
redis.call("PEXPIRE", key, ttl_ms)

return {allowed, math.floor(tokens), retry_after_ms}
