/**
 * metrics.mjs — T10 度量采集共享库
 *
 * 为 hooks 脚本提供结构化事件记录：把每次 hook 触发的 warning/violation/block
 * 写成一行 JSONL 到 .agents/metrics/ai-events.log，供 scripts/ai-metrics.mjs 月度汇总。
 *
 * 设计要点：
 *   - 只记「规则名 + 文件相对路径 + 事件类型 + 时间」，不记 diff 内容/密钥明文，避免泄露。
 *   - 写入失败静默忽略（hook 不能因度量失败而阻断开发）。
 *   - 路径归一化为正斜杠，便于跨平台聚合。
 *   - .agents/metrics/ 应加入 .gitignore（本地日志，不入库）。
 */

import { appendFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
// scripts/ai-hooks/lib -> 项目根
const ROOT = join(__dirname, '..', '..', '..');
const LOG_DIR = join(ROOT, '.agents', 'metrics');
const LOG_FILE = join(LOG_DIR, 'ai-events.log');

/**
 * 记录一条 hook 事件。
 * @param {object} evt
 * @param {'UserPromptSubmit'|'PostToolUse'|'Stop'} evt.hook      - hook 事件
 * @param {'warning'|'block'|'info'} evt.level                    - 级别
 * @param {string} evt.rule                                        - 规则名（如 'uni.request'、'生成文件手改'、'High Risk'）
 * @param {string} [evt.file]                                      - 相关文件相对路径（可空）
 * @param {string} [evt.detail]                                    - 简短补充（不含敏感信息）
 */
export function recordEvent({ hook, level, rule, file, detail }) {
  try {
    const line = JSON.stringify({
      ts: new Date().toISOString(),
      hook,
      level,
      rule,
      file: file ? String(file).replace(/\\/g, '/') : undefined,
      detail: detail ? String(detail).slice(0, 200) : undefined,
    });
    mkdirSync(LOG_DIR, { recursive: true });
    appendFileSync(LOG_FILE, line + '\n', 'utf8');
  } catch {
    // 度量失败不得影响 hook 主流程
  }
}

/**
 * 批量记录（同一 hook 产生的多条 violation）。
 * @param {string} hook
 * @param {Array<{rule: string, file?: string, detail?: string, level?: 'warning'|'block'|'info'}>} events
 */
export function recordEvents(hook, events) {
  for (const e of events) {
    recordEvent({ hook, level: e.level || 'warning', ...e });
  }
}

export { LOG_FILE, LOG_DIR };
