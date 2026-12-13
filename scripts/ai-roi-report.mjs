#!/usr/bin/env node
/**
 * ai-roi-report.mjs — 团队级 AI 效能 ROI 月报
 *
 * 只用 git log + .agents/metrics/ai-events.log 两个现成数据源，零依赖。
 * 产出高价值指标：一次通过率 / 交付周期缩短率 / 门禁拦截率。
 * 明确不使用代码行数、Token 消耗等易触发古德哈特定律的指标。
 *
 * 用法：
 *   node scripts/ai-roi-report.mjs                        # 本月
 *   node scripts/ai-roi-report.mjs --month=2026-12        # 指定月
 *   node scripts/ai-roi-report.mjs --month=2026-12 --baseline=2026-11
 *   node scripts/ai-roi-report.mjs --json                 # 结构化输出
 */
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

// 兼容两种位置：母仓 shared/scripts/ 与目标项目 scripts/
function findRoot() {
  let d = dirname(fileURLToPath(import.meta.url));
  while (d !== resolve(d, '..')) {
    if (existsSync(join(d, '.agents')) || existsSync(join(d, '.git'))) return d;
    d = resolve(d, '..');
  }
  return process.cwd();
}
const ROOT = findRoot();
const LOG = join(ROOT, '.agents', 'metrics', 'ai-events.log');

const args = process.argv.slice(2);
const val = (name) => args.find(a => a.startsWith(`--${name}=`))?.split('=')[1] ?? null;
const month = val('month') || new Date().toISOString().slice(0, 7);
const baselineMonth = val('baseline');
const JSON_OUT = args.includes('--json');

const AI_TRAILER = /AI-Workflow:\s*dev-[\w-]+/i;
const DEV_CMD = /\bdev-[a-z][\w-]*\b/i;
const TASK_ID = /\b[A-Z][A-Z0-9]+-\d+(?:-\d+)?\b/g;
const REWORK = /^(?:fix|fixup!?|hotfix|revert|wip\s*fix)(?:\(|[:\s])/i;

function monthRange(m) {
  const [y, mo] = m.split('-').map(Number);
  const start = `${m}-01`;
  const d = new Date(Date.UTC(y, mo, 1));
  const end = d.toISOString().slice(0, 10);
  return { start, end };
}

function readCommits(m) {
  const { start, end } = monthRange(m);
  let raw;
  try {
    raw = execFileSync(
      'git',
      ['log', `--since=${start}`, `--until=${end}`, `--format=%H%x1f%aI%x1f%s%x1f%b%x1e`],
      { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] },
    );
  } catch {
    return [];
  }
  return raw.split('\x1e').map(r => r.trim()).filter(Boolean).map(r => {
    const [hash, date, subject, body = ''] = r.split('\x1f');
    return { hash, date, subject, body, ts: Date.parse(date) };
  }).filter(c => !Number.isNaN(c.ts)).sort((a, b) => a.ts - b.ts);
}

function ids(text) {
  return [...new Set((text || '').match(TASK_ID) || [])];
}

function analyzeCommits(commits) {
  const ai = commits.filter(c => AI_TRAILER.test(c.body) || DEV_CMD.test(`${c.subject} ${c.body}`));
  const seen = new Set();
  let rework = 0;
  const perTask = new Map();

  for (const c of ai) {
    const taskIds = ids(`${c.subject} ${c.body}`);
    if (REWORK.test(c.subject) && taskIds.some(id => seen.has(id))) rework++;
    for (const id of taskIds) {
      const rec = perTask.get(id) || { first: c.ts, last: c.ts, commits: 0 };
      rec.first = Math.min(rec.first, c.ts);
      rec.last = Math.max(rec.last, c.ts);
      rec.commits++;
      perTask.set(id, rec);
    }
    for (const id of taskIds) seen.add(id);
  }

  const leadTimes = [...perTask.values()].map(r => (r.last - r.first) / 3600000);
  const avgHours = leadTimes.length
    ? leadTimes.reduce((a, b) => a + b, 0) / leadTimes.length
    : 0;

  return {
    totalCommits: commits.length,
    aiCommits: ai.length,
    rework,
    firstPassRate: ai.length ? 1 - rework / ai.length : null,
    tasks: perTask.size,
    avgLeadHours: avgHours,
  };
}

function readEvents(m) {
  if (!existsSync(LOG)) return [];
  try {
    return readFileSync(LOG, 'utf-8').split('\n').filter(Boolean).map(line => {
      try { return JSON.parse(line); } catch { return null; }
    }).filter(Boolean).filter(e => typeof e.ts === 'string' && e.ts.slice(0, 7) === m);
  } catch {
    return [];
  }
}

function analyzeEvents(events) {
  const blocks = events.filter(e => e.level === 'block');
  const warnings = events.filter(e => e.level === 'warning');
  const byRule = new Map();
  for (const e of [...blocks, ...warnings]) {
    byRule.set(e.rule, (byRule.get(e.rule) || 0) + 1);
  }
  const topRules = [...byRule.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
  const denom = blocks.length + warnings.length;
  return {
    blocks: blocks.length,
    warnings: warnings.length,
    interceptionRate: denom ? blocks.length / denom : null,
    topRules,
    highRiskHits: events.filter(e => e.rule === 'High Risk').length,
  };
}

const cur = analyzeCommits(readCommits(month));
const ev = analyzeEvents(readEvents(month));
const base = baselineMonth ? analyzeCommits(readCommits(baselineMonth)) : null;

const leadReduction = base && base.avgLeadHours > 0
  ? (base.avgLeadHours - cur.avgLeadHours) / base.avgLeadHours
  : null;

const pct = x => x == null ? '—' : `${(x * 100).toFixed(1)}%`;
const hours = h => h > 0 ? `${h.toFixed(1)}h` : '—';

const report = {
  month,
  baselineMonth,
  commits: cur,
  gates: ev,
  leadTimeReduction: leadReduction,
  caveats: [
    '一次通过率 = 1 - (返工提交 / AI 提交)，返工按 fix/revert 且引用已出现任务号近似判定。',
    '交付周期 = 同一任务号首末提交时间差；仅反映 git 可见的提交节奏，不等于真实需求周期。',
    '门禁拦截率 = block / (block + warning)，统计已触发的门禁，不代表线上缺陷率。',
    '禁止用代码行数 / Token 消耗作为效能指标（古德哈特定律）。',
  ],
};

if (JSON_OUT) {
  console.log(JSON.stringify(report, null, 2));
  process.exit(0);
}

const L = [];
L.push(`# AI 效能 ROI 月报（${month}）`);
L.push('');
L.push('> 数据源：`git log` + `.agents/metrics/ai-events.log`（本地，不入库）。高价值指标，不用代码行数 / Token。');
L.push('');
L.push('## 1. 核心指标');
L.push('');
L.push('| 指标 | 本月 | 说明 |');
L.push('| :--- | :--- | :--- |');
L.push(`| AI 提交占比 | ${cur.totalCommits ? pct(cur.aiCommits / cur.totalCommits) : '—'} | ${cur.aiCommits} / ${cur.totalCommits} 提交带 dev-* 或 AI-Workflow 标记 |`);
L.push(`| **一次通过率** | ${pct(cur.firstPassRate)} | 1 − 返工提交 / AI 提交 |`);
L.push(`| **交付周期** | ${hours(cur.avgLeadHours)} | 同任务号首末提交差均值（${cur.tasks} 个任务） |`);
L.push(`| **交付周期缩短率** | ${leadReduction == null ? '—' : pct(leadReduction)} | ${base ? `对比 ${base.avgLeadHours ? hours(base.avgLeadHours) : '—'}` : '需 --baseline=<月> 参数'} |`);
L.push(`| **门禁拦截率** | ${pct(ev.interceptionRate)} | ${ev.blocks} block / ${ev.blocks + ev.warnings} 触发 |`);
L.push('');
L.push('## 2. 门禁与风险');
L.push('');
L.push(`- 高风险链路命中：**${ev.highRiskHits}** 次`);
if (ev.topRules.length) {
  L.push('- 高频门禁规则：');
  for (const [rule, n] of ev.topRules) L.push(`  - ${rule}: ${n}`);
}
L.push('');
L.push('## 3. 口径与局限（对外汇报必读）');
L.push('');
for (const c of report.caveats) L.push(`- ${c}`);
L.push('');
L.push('## 4. 规则回流建议');
L.push('');
L.push('把高频门禁规则反馈到 `.agents/skills`，再用 `npm run check:adapters` 校验 adapter 一致性；值得长期保留的踩坑写入 `.agents/memory/`（根因 / 修法 / 关联）。');
L.push('');

console.log(L.join('\n'));
