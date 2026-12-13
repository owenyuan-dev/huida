/**
 * huida-chat uni-app JS SDK
 * 基于 uni.request 封装，兼容微信小程序、抖音小程序、支付宝小程序、H5 与 App。
 * 支持同步问答（全端稳定兼容）以及可选的 enableChunked 流式分块接收（自动降级）。
 */

function normalizeBaseUrl(url) {
  return String(url || '').replace(/\/+$/, '');
}

function buildApiUrl(baseUrl, path) {
  const cleanBase = normalizeBaseUrl(baseUrl);
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  if (cleanBase.endsWith('/api/v1') || cleanBase.endsWith('/api/gateway')) {
    return `${cleanBase}${cleanPath}`;
  }
  return `${cleanBase}/api/v1${cleanPath}`;
}

function decodeArrayBuffer(buffer) {
  if (!buffer) return '';
  if (typeof TextDecoder !== 'undefined') {
    try {
      return new TextDecoder('utf-8').decode(new Uint8Array(buffer));
    } catch (_err) {
      // fallback below
    }
  }
  // 小程序旧版基础库 UTF-8 解码兜底
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  try {
    return decodeURIComponent(escape(binary));
  } catch (_err) {
    return binary;
  }
}

export class UniHuidaClient {
  constructor(options = {}) {
    this.baseUrl = normalizeBaseUrl(options.baseUrl);
    this.widgetKey = options.widgetKey || '';
    this.bearerToken = options.bearerToken || '';
    this.timeout = options.timeout || 60000;
  }

  setAuth(auth = {}) {
    if (auth.widgetKey !== undefined) this.widgetKey = auth.widgetKey;
    if (auth.bearerToken !== undefined) this.bearerToken = auth.bearerToken;
  }

  buildHeaders() {
    const headers = { 'Content-Type': 'application/json' };
    if (this.widgetKey) headers['X-Widget-Key'] = this.widgetKey;
    if (this.bearerToken) headers.Authorization = `Bearer ${this.bearerToken}`;
    return headers;
  }

  fetchConfig() {
    return new Promise((resolve, reject) => {
      uni.request({
        url: buildApiUrl(this.baseUrl, '/widget/config'),
        method: 'GET',
        header: this.buildHeaders(),
        timeout: 15000,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res.data || {});
          } else {
            reject(new Error(`获取客服配置失败 (${res.statusCode})`));
          }
        },
        fail: (err) => reject(new Error(err?.errMsg || '网络请求失败')),
      });
    });
  }

  submitFeedback(logId, rating, note = '') {
    return new Promise((resolve, reject) => {
      uni.request({
        url: buildApiUrl(this.baseUrl, `/logs/${logId}/feedback`),
        method: 'POST',
        header: this.buildHeaders(),
        data: { rating, note },
        timeout: 15000,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res.data || {});
          } else {
            reject(new Error(`反馈提交失败 (${res.statusCode})`));
          }
        },
        fail: (err) => reject(new Error(err?.errMsg || '网络请求失败')),
      });
    });
  }

  chatSync(payload) {
    return new Promise((resolve, reject) => {
      uni.request({
        url: buildApiUrl(this.baseUrl, '/chat'),
        method: 'POST',
        header: this.buildHeaders(),
        data: payload,
        timeout: this.timeout,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res.data || {});
          } else {
            const detail = res.data?.detail || `HTTP ${res.statusCode}`;
            reject(new Error(String(detail)));
          }
        },
        fail: (err) => reject(new Error(err?.errMsg || '网络连接失败，请稍后重试')),
      });
    });
  }

  /**
   * 尝试使用小程序/H5 enableChunked 流式接收 SSE；若宿主不支持则自动回退至 chatSync。
   */
  chatStreamOrFallback(payload, handlers = {}) {
    const { onStatus, onCitations, onDelta, onDone, onError } = handlers;

    return new Promise((resolve, reject) => {
      let buffer = '';
      let currentEvent = 'message';
      let chunkedReceived = false;
      let settled = false;

      const finishFallback = () => {
        if (settled) return;
        this.chatSync(payload)
          .then((data) => {
            settled = true;
            if (Array.isArray(data.citations) && onCitations) onCitations(data.citations);
            if (data.answer && onDelta) onDelta(data.answer);
            if (onDone) onDone(data);
            resolve(data);
          })
          .catch((err) => {
            settled = true;
            if (onError) onError(err);
            reject(err);
          });
      };

      const processLine = (rawLine) => {
        const line = rawLine.trim();
        if (!line) return;
        if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim();
          return;
        }
        if (line.startsWith('data:')) {
          const rawJson = line.slice(5).trim();
          try {
            const data = JSON.parse(rawJson);
            if (currentEvent === 'status' && onStatus) onStatus(data);
            else if (currentEvent === 'citations' && onCitations) onCitations(data.citations || []);
            else if (currentEvent === 'delta' && onDelta) onDelta(data.content || data.text || '');
            else if (currentEvent === 'done') {
              settled = true;
              if (onDone) onDone(data);
              resolve(data);
            } else if (currentEvent === 'error') {
              settled = true;
              const err = new Error(data?.message || '流式生成失败');
              if (onError) onError(err);
              reject(err);
            }
          } catch (_err) {
            // ignore partial json
          }
        }
      };

      try {
        const requestTask = uni.request({
          url: buildApiUrl(this.baseUrl, '/chat/stream'),
          method: 'POST',
          header: { ...this.buildHeaders(), Accept: 'text/event-stream' },
          data: payload,
          enableChunked: true,
          timeout: this.timeout,
          success: (res) => {
            if (settled) return;
            if (res.statusCode >= 400) {
              finishFallback();
              return;
            }
            if (chunkedReceived) {
              if (buffer.trim()) {
                for (const rawLine of buffer.split(/\r?\n/)) {
                  processLine(rawLine);
                }
                buffer = '';
              }
              if (!settled) {
                settled = true;
                if (onDone) onDone({ is_refused: false });
                resolve({ streamed: true });
              }
              return;
            }
            // 宿主忽略了 enableChunked，直接一次性返回了 SSE 文本或降级
            if (typeof res.data === 'string' && res.data.includes('data:')) {
              this._parseSseBuffer(res.data, { onStatus, onCitations, onDelta, onDone, onError }, (ev) => {
                currentEvent = ev;
              });
              settled = true;
              resolve({ streamed: true });
            } else {
              finishFallback();
            }
          },
          fail: () => finishFallback(),
        });

        if (requestTask && typeof requestTask.onChunkReceived === 'function') {
          requestTask.onChunkReceived((res) => {
            chunkedReceived = true;
            buffer += decodeArrayBuffer(res.data);
            const lines = buffer.split(/\r?\n/);
            buffer = lines.pop() || '';
            for (const rawLine of lines) {
              processLine(rawLine);
            }
          });
        } else {
          // 宿主不支持 onChunkReceived，直接走同步接口
          finishFallback();
        }
      } catch (_err) {
        finishFallback();
      }
    });
  }

  _parseSseBuffer(text, handlers, setEvent) {
    let currentEvent = 'message';
    for (const rawLine of String(text).split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line) continue;
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
        setEvent(currentEvent);
      } else if (line.startsWith('data:')) {
        try {
          const data = JSON.parse(line.slice(5).trim());
          if (currentEvent === 'status' && handlers.onStatus) handlers.onStatus(data);
          else if (currentEvent === 'citations' && handlers.onCitations) handlers.onCitations(data.citations || []);
          else if (currentEvent === 'delta' && handlers.onDelta) handlers.onDelta(data.content || data.text || '');
          else if (currentEvent === 'done' && handlers.onDone) handlers.onDone(data);
          else if (currentEvent === 'error' && handlers.onError) {
            handlers.onError(new Error(data?.message || '流式生成失败'));
          }
        } catch (_err) {
          // ignore
        }
      }
    }
  }
}
