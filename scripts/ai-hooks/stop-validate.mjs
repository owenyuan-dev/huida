#!/usr/bin/env node
/**
 * stop-validate.mjs — 多技术栈通用 Stop Hook（任务收尾门禁提醒）
 */
import { execSync } from 'node:child_process';
import process from 'node:process';
import { recordEvent } from './lib/metrics.mjs';

function runGit(args) {
  try {
    return execSync(`git ${args}`, { encoding: 'utf8', stdio: ['pipe', 'pipe', 'ignore'] });
  } catch {
    return '';
  }
}

function getChangedFiles() {
  const out = [
    runGit('diff --name-only --cached'),
    runGit('diff --name-only'),
    runGit('ls-files --others --exclude-standard'),
  ].join('\n');
  return [...new Set(out.split('\n').map(f => f.trim()).filter(Boolean))];
}

const HIGH_RISK_KEYWORDS = ['pay', 'stripe', 'webhook', 'refund', 'order', 'wallet', 'auth', 'token', 'permission', 'quota', 'sql_guard'];
const CODE_EXTENSIONS = ['.ts', '.tsx', '.js', '.jsx', '.mjs', '.vue', '.py', '.java', '.sql', '.prisma'];

function isCodeFile(file) {
  const lower = file.toLowerCase();
  return CODE_EXTENSIONS.some(ext => lower.endsWith(ext));
}

function isHighRisk(file) {
  const n = file.replace(/\\/g, '/').toLowerCase();
  if (n.includes('migrations/') || n.endsWith('schema.prisma') || n.endsWith('.sql')) return true;
  return HIGH_RISK_KEYWORDS.some(k => n.includes(k));
}

function main() {
  const files = getChangedFiles();
  const highRiskFiles = files.filter(isHighRisk);
  const codeFiles = files.filter(isCodeFile);
  const warnings = [];

  if (highRiskFiles.length > 0) {
    warnings.push({
      rule: 'High Risk',
      detail: highRiskFiles.map(f => f.replace(/\\/g, '/')).join(','),
      msg: `[High Risk] 本次改动触及高风险文件：\n${highRiskFiles.map(f => `    - ${f.replace(/\\/g, '/')}`).join('\n')}\n  收尾输出必须包含 Impact Scope / Risks / Tests & Validation / Human Review Focus。`,
    });
  }

  if (codeFiles.length > 0) {
    warnings.push({
      rule: 'code-review 自审',
      detail: `${codeFiles.length} code files changed`,
      msg: `[dev-code-review] 检测到 ${codeFiles.length} 个代码文件变更，结束前请按 .agents/skills/dev-code-review/SKILL.md 完成安全/并发/正确性/可维护性/测试五维自审。`,
    });
  }

  if (files.length > 0) {
    warnings.push({
      rule: '输出五项齐全',
      msg: '[Stop] 确认交付五项齐全：Summary / Changed Files / Risks & Compatibility / Tests & Validation / Human Review Focus。',
    });
  }

  for (const w of warnings) {
    recordEvent({ hook: 'Stop', level: 'warning', rule: w.rule, detail: w.detail });
  }

  if (warnings.length > 0) {
    console.warn('\n⚠️  AI Hook [Stop] 收尾核验提示：\n');
    for (const w of warnings) console.warn(`  - ${w.msg}\n`);
  }
  process.exit(0);
}

main();
