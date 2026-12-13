/**
 * huida-widget.js — PC 无框架零依赖、Shadow DOM 样式隔离的企业知识库嵌入式客服插件
 *
 * 适用场景：任意原生 HTML / jQuery / PHP / JSP / ASP.NET / Vue / React / ERP / CRM / 客服工作台
 *
 * 方式 1（右下角悬浮客服球，一行引入）：
 * <script src="https://your-host/widget/huida-widget.js"
 *         data-api-base="/rag-api/api/v1"
 *         data-kb-ids="1"
 *         data-mode="float"
 *         data-title="企业知识库智能客服"
 *         data-handoff-url="https://work.weixin.qq.com/kfid/xxx"
 *         data-theme="#2080f0"></script>
 *
 * 方式 2（嵌入页面指定容器，如管理后台右侧栏 / 帮助中心）：
 * <div id="kb-sidebar" style="height: 600px;"></div>
 * <script src="https://your-host/widget/huida-widget.js"
 *         data-mode="inline"
 *         data-container="#kb-sidebar"
 *         data-api-base="/rag-api/api/v1"></script>
 *
 * 方式 3（纯 JS 动态挂载，适合登录后再初始化）：
 * window.HuidaWidget.mount('#kb-box', { apiBase: '/rag-api/api/v1', mode: 'inline', bearerToken: '...' });
 */
(function () {
  if (customElements.get('huida-widget')) return;

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function sanitizeThemeColor(color) {
    const val = String(color || '').trim();
    if (
      /^#[0-9a-fA-F]{3,8}$/.test(val) ||
      /^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(\s*,\s*(0|1|0?\.\d+))?\s*\)$/.test(val) ||
      /^[a-zA-Z]{3,20}$/.test(val)
    ) {
      return val;
    }
    return '#2080f0';
  }

  function isSafeHttpUrl(url) {
    try {
      const parsed = new URL(String(url || ''), window.location.origin);
      return parsed.protocol === 'http:' || parsed.protocol === 'https:';
    } catch {
      return false;
    }
  }

  function renderSimpleMarkdown(text, validRefs) {
    const lines = escapeHtml(text).split('\n');
    const out = [];
    for (const rawLine of lines) {
      let line = rawLine;
      if (/^#{1,4}\s+/.test(line)) {
        line = `<strong>${line.replace(/^#{1,4}\s+/, '')}</strong>`;
      } else if (/^[-*]\s+/.test(line)) {
        line = `&bull; ${line.slice(2)}`;
      }
      line = line
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/`([^`]+)`/g, '<code>$1</code>');
      if (validRefs && validRefs.size > 0) {
        line = line.replace(/(<[^>]+>)|\[(\d+)\]/g, (full, tag, num) => {
          if (tag) return tag;
          return validRefs.has(Number(num)) ? `<span class="cit-badge" data-ref="${num}">[${num}]</span>` : full;
        });
      }
      out.push(line);
    }
    return out.join('<br/>');
  }

  class HuidaWidgetElement extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: 'open' });
      this._open = false;
      this._streaming = false;
      this._abortController = null;
      this._messages = [];
      this._listeners = {};
      this._config = {
        mode: 'float', // 'float' | 'inline'
        apiBase: '/rag-api/api/v1',
        kbIds: null,
        title: '企业知识库智能客服',
        welcome: '您好！请输入您想咨询的企业制度、产品手册或技术问题。',
        theme: '#2080f0',
        widgetKey: '',
        bearerToken: '',
        userId: 'embedded_widget',
        extraContext: '',
        handoffText: '转人工客服',
        handoffUrl: '',
        maxPerDoc: 3,
        sessionMemory: true,
        suggested: [
          '智检通系统对服务器内存和数据库有什么要求？',
          '运营角色和客服角色的权限有什么区别？',
          '可信人工智能白皮书提出了哪五项核心特征？',
        ],
      };
    }

    connectedCallback() {
      this._readAttributes();
      if (this._config.mode === 'inline') {
        this._open = true;
      }
      this._render();
      this._loadRemoteConfig();
    }

    disconnectedCallback() {
      this.stop();
    }

    _readAttributes() {
      const attrs = {
        mode: this.getAttribute('data-mode'),
        apiBase: this.getAttribute('data-api-base'),
        kbIdsRaw: this.getAttribute('data-kb-ids'),
        title: this.getAttribute('data-title'),
        theme: this.getAttribute('data-theme'),
        widgetKey: this.getAttribute('data-widget-key'),
        userId: this.getAttribute('data-user-id'),
        extraContext: this.getAttribute('data-extra-context'),
        handoffText: this.getAttribute('data-handoff-text'),
        handoffUrl: this.getAttribute('data-handoff-url'),
      };
      if (attrs.mode === 'inline' || attrs.mode === 'float') this._config.mode = attrs.mode;
      if (attrs.apiBase) this._config.apiBase = attrs.apiBase.replace(/\/+$/, '');
      if (attrs.kbIdsRaw) {
        this._config.kbIds = attrs.kbIdsRaw
          .split(',')
          .map((s) => Number(s.trim()))
          .filter((n) => !Number.isNaN(n) && n > 0);
      }
      if (attrs.title) this._config.title = attrs.title;
      if (attrs.theme) this._config.theme = sanitizeThemeColor(attrs.theme);
      if (attrs.widgetKey) this._config.widgetKey = attrs.widgetKey;
      if (attrs.userId) this._config.userId = attrs.userId;
      if (attrs.extraContext) this._config.extraContext = attrs.extraContext;
      if (attrs.handoffText) this._config.handoffText = attrs.handoffText;
      if (attrs.handoffUrl) this._config.handoffUrl = attrs.handoffUrl;
    }

    configure(options = {}) {
      Object.assign(this._config, options);
      this._config.theme = sanitizeThemeColor(this._config.theme);
      if (this._config.apiBase) this._config.apiBase = this._config.apiBase.replace(/\/+$/, '');
      if (this._config.mode === 'inline') this._open = true;
    }

    on(eventName, handler) {
      if (!this._listeners[eventName]) this._listeners[eventName] = [];
      this._listeners[eventName].push(handler);
      return () => {
        this._listeners[eventName] = (this._listeners[eventName] || []).filter((h) => h !== handler);
      };
    }

    _emit(eventName, detail) {
      for (const fn of this._listeners[eventName] || []) {
        try {
          fn(detail);
        } catch {
          // ignore listener error
        }
      }
      this.dispatchEvent(new CustomEvent(`huida:${eventName}`, { detail, bubbles: true, composed: true }));
    }

    async _loadRemoteConfig() {
      try {
        const resp = await fetch(`${this._config.apiBase}/widget/config`, {
          headers: this._headers(),
        });
        if (!resp.ok) return;
        const data = await resp.json();
        if (!this.getAttribute('data-title') && data.title) this._config.title = data.title;
        if (data.welcome) this._config.welcome = data.welcome;
        if (!this._config.kbIds && Array.isArray(data.default_kb_ids) && data.default_kb_ids.length) {
          this._config.kbIds = data.default_kb_ids;
        }
        if (Array.isArray(data.suggested_questions) && data.suggested_questions.length) {
          this._config.suggested = data.suggested_questions;
        }
        this._syncHeaderAndWelcome();
      } catch {
        // 离线或跨域受限时保持本地默认配置
      }
    }

    setAuth({ bearerToken, widgetKey, kbIds } = {}) {
      if (bearerToken !== undefined) this._config.bearerToken = bearerToken;
      if (widgetKey !== undefined) this._config.widgetKey = widgetKey;
      if (kbIds !== undefined) this._config.kbIds = kbIds;
    }

    setContext({ userId, extraContext, handoffUrl } = {}) {
      if (userId !== undefined) this._config.userId = userId;
      if (extraContext !== undefined) this._config.extraContext = extraContext;
      if (handoffUrl !== undefined) this._config.handoffUrl = handoffUrl;
    }

    open() {
      this._open = true;
      this.shadowRoot.querySelector('.panel')?.classList.add('open');
      this.shadowRoot.querySelector('.input')?.focus();
    }

    close() {
      if (this._config.mode === 'inline') return;
      this._open = false;
      this.shadowRoot.querySelector('.panel')?.classList.remove('open');
    }

    stop() {
      if (this._abortController) {
        this._abortController.abort();
        this._abortController = null;
      }
      this._streaming = false;
      const sendBtn = this.shadowRoot.querySelector('.send-btn');
      if (sendBtn) {
        sendBtn.disabled = false;
        sendBtn.textContent = '发送';
      }
    }

    clear() {
      this.stop();
      this._messages = [];
      this._syncHeaderAndWelcome();
    }

    ask(question) {
      if (!question || !question.trim()) return;
      this.open();
      this._sendQuestion(question.trim());
    }

    _headers() {
      const h = { 'Content-Type': 'application/json' };
      if (this._config.widgetKey) h['X-Widget-Key'] = this._config.widgetKey;
      if (this._config.bearerToken) h['Authorization'] = `Bearer ${this._config.bearerToken}`;
      return h;
    }

    _render() {
      const theme = this._config.theme;
      const isInline = this._config.mode === 'inline';

      this.shadowRoot.innerHTML = `
        <style>
          :host {
            all: initial;
            display: ${isInline ? 'block' : 'contents'};
            width: ${isInline ? '100%' : 'auto'};
            height: ${isInline ? '100%' : 'auto'};
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
          }
          .launcher {
            position: fixed; right: 24px; bottom: 24px; z-index: 2147483000;
            width: 56px; height: 56px; border-radius: 50%; border: none; cursor: pointer;
            background: ${theme}; color: #fff; box-shadow: 0 8px 24px rgba(0,0,0,0.2);
            display: ${isInline ? 'none' : 'flex'}; align-items: center; justify-content: center; font-size: 24px;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
          }
          .launcher:hover { transform: scale(1.06); box-shadow: 0 12px 28px rgba(0,0,0,0.26); }
          .panel {
            ${
              isInline
                ? 'position: relative; width: 100%; height: 100%; min-height: 460px; display: flex; box-shadow: 0 4px 16px rgba(15,23,42,0.08);'
                : 'position: fixed; right: 24px; bottom: 92px; z-index: 2147483000; width: 400px; max-width: calc(100vw - 24px); height: 590px; max-height: calc(100vh - 116px); display: none; box-shadow: 0 16px 48px rgba(15,23,42,0.22);'
            }
            background: #fff; border-radius: 14px;
            border: 1px solid #e5e7eb; flex-direction: column; overflow: hidden;
          }
          .panel.open { display: flex; }
          .header {
            background: ${theme}; color: #fff; padding: 12px 16px;
            display: flex; align-items: center; justify-content: space-between;
          }
          .header-title { font-size: 15px; font-weight: 600; }
          .header-sub { font-size: 11px; opacity: 0.85; margin-top: 2px; }
          .header-actions { display: flex; align-items: center; gap: 6px; }
          .hdr-btn {
            background: rgba(255,255,255,0.18); border: none; color: #fff;
            height: 28px; padding: 0 8px; border-radius: 6px; cursor: pointer; font-size: 12px;
          }
          .hdr-btn:hover { background: rgba(255,255,255,0.28); }
          .messages {
            flex: 1; overflow-y: auto; padding: 14px; background: #f8fafc;
            display: flex; flex-direction: column; gap: 12px;
          }
          .bubble {
            max-width: 88%; padding: 10px 12px; border-radius: 10px;
            font-size: 13.5px; line-height: 1.6; word-break: break-word;
          }
          .bubble.user { align-self: flex-end; background: ${theme}; color: #fff; }
          .bubble.bot { align-self: flex-start; background: #fff; color: #1f2937; border: 1px solid #e5e7eb; }
          .stage { font-size: 11.5px; color: #2563eb; margin-bottom: 6px; }
          .suggested { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
          .chip {
            font-size: 12px; padding: 5px 9px; border-radius: 14px; cursor: pointer;
            background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;
          }
          .chip:hover { background: #dbeafe; }
          .cit-badge {
            display: inline-block; padding: 0 4px; margin: 0 2px; border-radius: 4px;
            background: #dbeafe; color: #1d4ed8; font-size: 11.5px; font-weight: 600; cursor: pointer;
          }
          .cit-list { margin-top: 8px; padding-top: 6px; border-top: 1px dashed #e5e7eb; display: flex; flex-wrap: wrap; gap: 4px; }
          .cit-tag {
            font-size: 11px; padding: 2px 6px; border-radius: 4px; background: #f1f5f9;
            color: #334155; cursor: pointer; border: 1px solid #cbd5e1;
          }
          .cit-preview {
            margin-top: 6px; padding: 8px; border-radius: 6px; background: #eff6ff;
            border-left: 3px solid ${theme}; font-size: 12px; color: #1e3a8a; white-space: pre-wrap;
          }
          .handoff-box {
            margin-top: 10px; padding: 8px 10px; border-radius: 8px;
            background: #fff7ed; border: 1px solid #fed7aa; font-size: 12px; color: #9a3412;
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
          }
          .handoff-btn {
            background: #ea580c; color: #fff; border: none; border-radius: 6px;
            padding: 5px 10px; font-size: 12px; cursor: pointer; white-space: nowrap;
          }
          .handoff-btn:hover { background: #c2410c; }
          .feedback-bar {
            margin-top: 6px; display: flex; align-items: center; gap: 6px; font-size: 11px; color: #94a3b8;
          }
          .fb-btn {
            background: transparent; border: 1px solid #e2e8f0; border-radius: 4px;
            padding: 1px 6px; cursor: pointer; font-size: 11px; color: #64748b;
          }
          .fb-btn.active { background: #eff6ff; border-color: ${theme}; color: ${theme}; }
          .footer {
            padding: 10px 12px; border-top: 1px solid #e5e7eb; background: #fff;
            display: flex; gap: 8px; align-items: center;
          }
          .input {
            flex: 1; border: 1px solid #d1d5db; border-radius: 8px; padding: 8px 10px;
            font-size: 13px; outline: none; font-family: inherit;
          }
          .input:focus { border-color: ${theme}; }
          .send-btn {
            background: ${theme}; color: #fff; border: none; border-radius: 8px;
            padding: 8px 14px; font-size: 13px; font-weight: 500; cursor: pointer;
          }
          .send-btn:disabled { opacity: 0.55; cursor: not-allowed; }
          code { background: #f1f5f9; padding: 1px 4px; border-radius: 4px; font-size: 12px; }
        </style>

        <button class="launcher" title="打开企业知识库智能客服" aria-label="打开智能客服">💬</button>

        <div class="panel ${isInline ? 'open' : ''}" role="dialog" aria-label="企业知识库智能客服">
          <div class="header">
            <div>
              <div class="header-title"></div>
              <div class="header-sub">RAG 混合检索 · 原文页码溯源</div>
            </div>
            <div class="header-actions">
              <button class="hdr-btn clear-btn" title="清空会话">清空</button>
              ${isInline ? '' : '<button class="hdr-btn close-btn" title="关闭">×</button>'}
            </div>
          </div>
          <div class="messages"></div>
          <div class="footer">
            <input class="input" type="text" placeholder="请输入问题，按 Enter 发送..." />
            <button class="send-btn">发送</button>
          </div>
        </div>
      `;

      const launcher = this.shadowRoot.querySelector('.launcher');
      const closeBtn = this.shadowRoot.querySelector('.close-btn');
      const clearBtn = this.shadowRoot.querySelector('.clear-btn');
      const input = this.shadowRoot.querySelector('.input');
      const sendBtn = this.shadowRoot.querySelector('.send-btn');

      launcher?.addEventListener('click', () => (this._open ? this.close() : this.open()));
      closeBtn?.addEventListener('click', () => this.close());
      clearBtn?.addEventListener('click', () => this.clear());
      sendBtn.addEventListener('click', () => {
        if (this._streaming) {
          this.stop();
          return;
        }
        const val = input.value.trim();
        if (val) {
          input.value = '';
          this._sendQuestion(val);
        }
      });
      input.addEventListener('keydown', (e) => {
        if (e.isComposing || e.keyCode === 229) return;
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          sendBtn.click();
        }
      });

      this._syncHeaderAndWelcome();
    }

    _syncHeaderAndWelcome() {
      const titleEl = this.shadowRoot.querySelector('.header-title');
      if (titleEl) titleEl.textContent = this._config.title;
      if (this._messages.length === 0) {
        const box = this.shadowRoot.querySelector('.messages');
        if (!box) return;
        box.innerHTML = '';
        const welcomeDiv = document.createElement('div');
        welcomeDiv.className = 'bubble bot';
        welcomeDiv.innerHTML = `<div>${escapeHtml(this._config.welcome)}</div>`;
        const sug = document.createElement('div');
        sug.className = 'suggested';
        for (const q of this._config.suggested) {
          const btn = document.createElement('button');
          btn.className = 'chip';
          btn.textContent = q;
          btn.addEventListener('click', () => this._sendQuestion(q));
          sug.appendChild(btn);
        }
        welcomeDiv.appendChild(sug);
        box.appendChild(welcomeDiv);
      }
    }

    _scrollIfNearBottom(box, force = false) {
      if (!box) return;
      if (force || box.scrollHeight - box.scrollTop - box.clientHeight < 90) {
        box.scrollTop = box.scrollHeight;
      }
    }

    _buildContextualQuestion(question) {
      const ctxParts = [];
      if (this._config.extraContext) {
        ctxParts.push(`业务上下文: ${this._config.extraContext}`);
      }
      if (this._config.sessionMemory && this._messages.length > 0) {
        const recent = [];
        for (let i = Math.max(0, this._messages.length - 4); i < this._messages.length; i += 2) {
          const u = this._messages[i];
          const b = this._messages[i + 1];
          if (u?.role === 'user' && b?.role === 'bot' && b.content) {
            recent.push(`问:${u.content.slice(0, 60)} / 答:${b.content.slice(0, 80).replace(/\n/g, ' ')}`);
          }
        }
        if (recent.length) {
          ctxParts.push(`近期对话:${recent.slice(-2).join(' | ')}`);
        }
      }
      return ctxParts.length ? `[${ctxParts.join(' | ')}] 当前问题:${question}` : question;
    }

    async _sendQuestion(question) {
      if (this._streaming) return;
      this._streaming = true;
      this._abortController = new AbortController();
      const sendBtn = this.shadowRoot.querySelector('.send-btn');
      const box = this.shadowRoot.querySelector('.messages');
      sendBtn.textContent = '停止';
      sendBtn.disabled = false;

      const finalQuestion = this._buildContextualQuestion(question);
      this._messages.push({ role: 'user', content: question });
      const userEl = document.createElement('div');
      userEl.className = 'bubble user';
      userEl.textContent = question;
      box.appendChild(userEl);

      const botEl = document.createElement('div');
      botEl.className = 'bubble bot';
      const stageEl = document.createElement('div');
      stageEl.className = 'stage';
      stageEl.textContent = '正在检索企业知识库...';
      const bodyEl = document.createElement('div');
      const citListEl = document.createElement('div');
      citListEl.className = 'cit-list';
      citListEl.style.display = 'none';
      const previewEl = document.createElement('div');
      previewEl.className = 'cit-preview';
      previewEl.style.display = 'none';
      const handoffEl = document.createElement('div');
      handoffEl.className = 'handoff-box';
      handoffEl.style.display = 'none';
      const feedbackEl = document.createElement('div');
      feedbackEl.className = 'feedback-bar';
      feedbackEl.style.display = 'none';

      botEl.append(stageEl, bodyEl, citListEl, previewEl, handoffEl, feedbackEl);
      box.appendChild(botEl);
      this._scrollIfNearBottom(box, true);

      let fullText = '';
      let citations = [];
      let validRefs = new Set();
      let isRefused = false;
      let refusalReason = '';
      let logId = null;

      const showPreview = (cit) => {
        previewEl.style.display = 'block';
        previewEl.textContent = `[${cit.ref_index}] ${cit.filename} · 第 ${cit.page_no} 页\n${cit.snippet}`;
        this._scrollIfNearBottom(box, true);
      };

      const renderCitations = (list) => {
        citations = list || [];
        validRefs = new Set(citations.map((c) => Number(c.ref_index)));
        if (!citations.length) return;
        citListEl.style.display = 'flex';
        citListEl.innerHTML = '';
        for (const c of citations) {
          const tag = document.createElement('span');
          tag.className = 'cit-tag';
          tag.textContent = `[${c.ref_index}] ${c.filename} P${c.page_no}`;
          tag.addEventListener('click', () => showPreview(c));
          citListEl.appendChild(tag);
        }
      };

      const renderHandoff = (reason) => {
        handoffEl.style.display = 'flex';
        handoffEl.innerHTML = '';
        const span = document.createElement('span');
        span.textContent = '未命中确切答案，需要人工专员协助？';
        const btn = document.createElement('button');
        btn.className = 'handoff-btn';
        btn.textContent = this._config.handoffText || '转人工客服';
        btn.addEventListener('click', () => {
          this._emit('handoff', { question, reason, userId: this._config.userId });
          if (this._config.handoffUrl && isSafeHttpUrl(this._config.handoffUrl)) {
            window.open(this._config.handoffUrl, '_blank', 'noopener,noreferrer');
          }
        });
        handoffEl.append(span, btn);
      };

      const renderFeedback = () => {
        feedbackEl.style.display = 'flex';
        feedbackEl.innerHTML = '<span>回答有帮助吗？</span>';
        const copyBtn = document.createElement('button');
        copyBtn.className = 'fb-btn';
        copyBtn.textContent = '📋 复制';
        copyBtn.addEventListener('click', async () => {
          try {
            await navigator.clipboard.writeText(fullText);
            copyBtn.textContent = '✓ 已复制';
            setTimeout(() => {
              copyBtn.textContent = '📋 复制';
            }, 1500);
          } catch {
            // ignore
          }
        });
        const up = document.createElement('button');
        up.className = 'fb-btn';
        up.textContent = '👍 有用';
        const down = document.createElement('button');
        down.className = 'fb-btn';
        down.textContent = '👎 没解决';
        const postFeedback = (rating) => {
          if (!logId) return;
          fetch(`${this._config.apiBase}/logs/${logId}/feedback`, {
            method: 'POST',
            headers: this._headers(),
            body: JSON.stringify({ rating }),
          }).catch(() => {});
        };
        up.addEventListener('click', () => {
          up.classList.add('active');
          down.classList.remove('active');
          postFeedback(1);
          this._emit('feedback', { question, logId, rating: 'up' });
        });
        down.addEventListener('click', () => {
          down.classList.add('active');
          up.classList.remove('active');
          postFeedback(-1);
          this._emit('feedback', { question, logId, rating: 'down' });
          renderHandoff('user_unsatisfied');
        });
        feedbackEl.append(copyBtn, up, down);
      };

      bodyEl.addEventListener('click', (ev) => {
        const ref = ev.target?.dataset?.ref;
        if (!ref) return;
        const found = citations.find((c) => String(c.ref_index) === String(ref));
        if (found) showPreview(found);
      });

      const payload = {
        question: finalQuestion,
        kb_ids: this._config.kbIds,
        retrieval_mode: 'hybrid',
        use_rerank: true,
        use_parent_context: true,
        use_query_rewrite: true,
        use_semantic_cache: true,
        max_per_doc: this._config.maxPerDoc,
        user_id: this._config.userId || 'embedded_widget',
      };

      let aborted = false;
      try {
        const resp = await fetch(`${this._config.apiBase}/chat/stream`, {
          method: 'POST',
          headers: this._headers(),
          body: JSON.stringify(payload),
          signal: this._abortController.signal,
        });
        if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);

        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buf = '';
        let streamErrMsg = '';

        const handleBlock = (block) => {
          let ev = 'message';
          const lines = [];
          for (const l of block.split('\n')) {
            if (l.startsWith('event:')) ev = l.slice(6).trim();
            else if (l.startsWith('data:')) lines.push(l.slice(5).trim());
          }
          if (!lines.length) return;
          try {
            const data = JSON.parse(lines.join('\n'));
            if (ev === 'status') stageEl.textContent = data.message || '';
            else if (ev === 'citations') renderCitations(data.citations);
            else if (ev === 'delta') {
              stageEl.style.display = 'none';
              fullText += data.content || '';
              bodyEl.innerHTML = renderSimpleMarkdown(fullText, validRefs);
              this._scrollIfNearBottom(box, false);
            } else if (ev === 'done') {
              stageEl.style.display = 'none';
              isRefused = Boolean(data.is_refused);
              refusalReason = data.refusal_reason || '';
              logId = data.log_id || null;
              this._emit('reply', data);
            } else if (ev === 'error') {
              streamErrMsg = data.message || 'stream_error';
            }
          } catch {
            // ignore chunk error
          }
        };

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          const blocks = buf.split('\n\n');
          buf = blocks.pop() || '';
          for (const b of blocks) {
            if (b.trim()) handleBlock(b);
          }
        }
        if (buf.trim()) handleBlock(buf);
        if (streamErrMsg) throw new Error(streamErrMsg);
      } catch (streamErr) {
        if (streamErr?.name === 'AbortError') {
          aborted = true;
          stageEl.style.display = 'none';
          if (!fullText) bodyEl.textContent = '（已停止生成）';
        } else {
          // SSE 不可用时自动降级到同步 /chat 接口
          try {
            stageEl.textContent = '流式通道受限，已自动切换同步模式...';
            const syncResp = await fetch(`${this._config.apiBase}/chat`, {
              method: 'POST',
              headers: this._headers(),
              body: JSON.stringify(payload),
              signal: this._abortController.signal,
            });
            if (!syncResp.ok) throw new Error(`HTTP ${syncResp.status}`);
            const data = await syncResp.json();
            stageEl.style.display = 'none';
            fullText = data.answer || '暂无回答';
            isRefused = Boolean(data.is_refused);
            refusalReason = data.refusal_reason || '';
            logId = data.log_id || null;
            renderCitations(data.citations);
            bodyEl.innerHTML = renderSimpleMarkdown(fullText, validRefs);
            this._emit('reply', data);
          } catch (err) {
            if (err?.name === 'AbortError') {
              aborted = true;
              stageEl.style.display = 'none';
              if (!fullText) bodyEl.textContent = '（已停止生成）';
            } else {
              stageEl.style.display = 'none';
              isRefused = true;
              refusalReason = err.message || 'network_error';
              bodyEl.textContent = `服务连接失败：${refusalReason}`;
            }
          }
        }
      } finally {
        if (fullText && !aborted) {
          this._messages.push({ role: 'bot', content: fullText });
        } else if (!aborted) {
          this._messages.pop();
        }
        if (isRefused) {
          renderHandoff(refusalReason);
        } else if (fullText && !aborted) {
          renderFeedback();
        }
        this._streaming = false;
        this._abortController = null;
        sendBtn.disabled = false;
        sendBtn.textContent = '发送';
        this._scrollIfNearBottom(box, false);
      }
    }
  }

  customElements.define('huida-widget', HuidaWidgetElement);

  const PASSTHROUGH_ATTRS = [
    'data-mode',
    'data-api-base',
    'data-kb-ids',
    'data-title',
    'data-theme',
    'data-widget-key',
    'data-user-id',
    'data-extra-context',
    'data-handoff-text',
    'data-handoff-url',
  ];

  function createHandle(el) {
    return {
      element: el,
      open: () => el.open(),
      close: () => el.close(),
      clear: () => el.clear(),
      stop: () => el.stop(),
      ask: (q) => el.ask(q),
      setAuth: (opts) => el.setAuth(opts),
      setContext: (opts) => el.setContext(opts),
      on: (eventName, fn) => el.on(eventName, fn),
    };
  }

  function mountWidget(target, options = {}) {
    const container = typeof target === 'string' ? document.querySelector(target) : target || document.body;
    if (!container) return null;
    const el = document.createElement('huida-widget');
    el.configure(options);
    container.appendChild(el);
    return createHandle(el);
  }

  const currentScript = document.currentScript;
  function mountFromScript() {
    const autoMount = currentScript?.getAttribute('data-auto-mount');
    if (autoMount === 'false') {
      window.HuidaWidget = { mount: mountWidget };
      return;
    }
    if (document.querySelector('huida-widget')) return;

    const el = document.createElement('huida-widget');
    let targetEl = document.body;
    if (currentScript) {
      for (const attr of PASSTHROUGH_ATTRS) {
        const v = currentScript.getAttribute(attr);
        if (v) el.setAttribute(attr, v);
      }
      const containerSelector = currentScript.getAttribute('data-container');
      if (containerSelector) {
        const found = document.querySelector(containerSelector);
        if (found) targetEl = found;
      }
    }
    targetEl.appendChild(el);
    window.HuidaWidget = {
      ...createHandle(el),
      mount: mountWidget,
    };
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountFromScript);
  } else {
    mountFromScript();
  }
})();
