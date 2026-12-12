/**
 * ai-metrics.mjs — T10 AI 使用度量月度汇总
 *
 * 读取 .agents/metrics/ai-events.log（由 hooks 脚本写入的 JSONL），
 * 按月汇总为团队复盘报告。指标对齐 T10 文档：产出/质量/多端/效率/门禁。
 *
 * 用法：
 *   node scripts/ai-hooks/ai-metrics.mjs                # 汇总本月
 *   node scripts/ai-hooks/ai-metrics.mjs --month=2026-06 # 汇总指定月
 *
 * 数据源：.agents/metrics/ai-events.log（本地，gitignore，不入库）
 * 输出：stdout（可直接粘到月度复盘模板）
 */

import { readFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const LOG_FILE = join(ROOT, '.agents', 'metrics', 'ai-events.log');

// ---- 参数解析 ----
function parseArgs() {
  const arg = process.argv.slice(2).find(a => a.startsWith('--month='));
  if (arg) return arg.split('=')[1].trim();
  // 默认本月（UTC，与 hooks 记录的 ts 一致）
  return new Date().toISOString().slice(0, 7);
}

// ---- 读取并过滤事件 ----
function loadEvents(month) {
  if (!existsSync(LOG_FILE)) return [];
  const raw = readFileSync(LOG_FILE, 'utf-8');
  return raw
    .split('\n')
    .filter(Boolean)
    .map((line) => {
      try {
        return JSON.parse(line);
      } catch {
        return null;
      }
    })
    .filter(Boolean)
    .filter((e) => typeof e.ts === 'string' && e.ts.slice(0, 7) === month);
}

// ---- 汇总 ----
function summarize(events) {
  const by = (fn) => {
    const m = new Map();
    for (const e of events) {
      const k = fn(e) || '(未分类)';
      m.set(k, (m.get(k) || 0) + 1);
    }
    return [...m.entries()].sort((a, b) => b[1] - a[1]);
  };

  const total = events.length;
  const blocks = events.filter((e) => e.level === 'block');
  const warnings = events.filter((e) => e.level === 'warning');
  const byHook = by((e) => e.hook);
  const byRule = by((e) => e.rule);
  const byLevel = by((e) => e.level);

  // 高频违规 TOP10（warning + block，排除纯提醒类如「输出五项齐全」）
  const REMIND_RULES = new Set(['输出五项齐全']);
  const violations = events.filter((e) => !REMIND_RULES.has(e.rule));
  const topViolations = (() => {
    const m = new Map();
    for (const e of violations) {
      m.set(e.rule, (m.get(e.rule) || 0) + 1);
    }
    return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10);
  })();

  // 高风险文件命中（detail 里逗号分隔的文件列表）
  const highRiskFiles = new Map();
  for (const e of events.filter((e) => e.rule === 'High Risk' && e.detail)) {
    for (const f of e.detail.split(',').filter(Boolean)) {
      highRiskFiles.set(f, (highRiskFiles.get(f) || 0) + 1);
    }
  }

  return { total, blocks, warnings, byHook, byRule, byLevel, topViolations, highRiskFiles };
}

// ---- 渲染报告 ----
function render(month, s) {
  const L = [];
  L.push(`# AI 使用度量月报（${month}）`);
  L.push('');
  L.push('> 数据源：.agents/metrics/ai-events.log（hooks 自动采集，本地不入库）');
  L.push('> 生成命令：pnpm ai:metrics');
  L.push('');

  L.push('## 1. 概览');
  L.push('');
  L.push(`- 总事件数：**${s.total}**`);
  L.push(`- 阻断（block）：**${s.blocks.length}**`);
  L.push(`- 提醒（warning）：**${s.warnings.length}**`);
  L.push('');

  L.push('## 2. 按 hook 事件分布');
  L.push('');
  L.push('| Hook | 次数 |');
  L.push('|------|------|');
  for (const [k, v] of s.byHook) L.push(`| ${k} | ${v} |`);
  L.push('');

  L.push('## 3. 高频违规 TOP10（门禁类，排除纯提醒）');
  L.push('');
  if (s.topViolations.length === 0) {
    L.push('（本月无违规记录）');
  } else {
    L.push('| 规则 | 次数 |');
    L.push('|------|------|');
    for (const [k, v] of s.topViolations) L.push(`| ${k} | ${v} |`);
  }
  L.push('');

  L.push('## 4. 高风险文件命中频次');
  L.push('');
  if (s.highRiskFiles.size === 0) {
    L.push('（本月无高风险文件改动命中）');
  } else {
    L.push('| 文件 | 命中次数 |');
    L.push('|------|----------|');
    for (const [f, v] of [...s.highRiskFiles.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10)) {
      L.push(`| ${f} | ${v} |`);
    }
  }
  L.push('');

  L.push('## 5. 规则回流建议');
  L.push('');
  L.push('将本节高频违规反馈到 `.agents/skills` / `.agents/workflows`，再用 `pnpm check:adapters` 同步两端 adapter。');
  L.push('');

  return L.join('\n');
}

// ---- 主流程 ----
function main() {
  const month = parseArgs();
  const events = loadEvents(month);
  if (events.length === 0) {
    console.log(`# AI 使用度量月报（${month}）`);
    console.log('');
    console.log(`> 无数据。检查 .agents/metrics/ai-events.log 是否存在，或确认月份参数（当前：${month}）。`);
    process.exit(0);
  }
  const s = summarize(events);
  console.log(render(month, s));
}

main();
