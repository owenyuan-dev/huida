#!/usr/bin/env node
/**
 * post-edit-check.mjs — 多技术栈自适应 PostToolUse Hook（读取 .agents/stack-profile.json）
 *
 * 按当前仓库安装的 flavors 动态启用规则（消除纯 Web / React / 后端仓库误报 uni-app 规则的问题）：
 *   - 通用：禁止手改生成物、禁止无意义 `as any`、高风险链路改动提示
 *   - Vue 栈（vue-base/admin-naive/uni-app）：`.vue` 必须 `<script setup lang="ts">`
 *   - uni-app 专属：禁止直连 `uni.request`、`window/document/localStorage` 未隔离、新增页面漏改 `pages.config.ts`
 *   - Python 后端（backend-python）：检测 `async def` 内疑似同步 `requests.` / `time.sleep(` 调用
 */
import { execSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { recordEvents } from './lib/metrics.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');

function loadFlavors() {
  const profilePath = join(ROOT, '.agents', 'stack-profile.json');
  if (!existsSync(profilePath)) return new Set();
  try {
    const data = JSON.parse(readFileSync(profilePath, 'utf8'));
    return new Set(data.flavors ?? []);
  } catch {
    return new Set();
  }
}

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

function readFile(relPath) {
  try {
    return readFileSync(relPath, 'utf8');
  } catch {
    return '';
  }
}

const GENERATED_FILES = ['src/pages.json', 'pages.json', 'src/manifest.json', 'manifest.json'];
const GENERATED_DIRS = ['src/generated/', 'packages/contract/dist/'];
const HIGH_RISK_KEYWORDS = ['pay', 'stripe', 'webhook', 'refund', 'order', 'wallet', 'auth', 'token', 'permission', 'quota', 'sql_guard'];
const SCAN_PREFIXES = ['src/', 'apps/', 'packages/', 'server/', 'web/', 'mcp_server/'];

function norm(f) {
  return f.replace(/\\/g, '/');
}

function isGenerated(f) {
  const n = norm(f);
  return GENERATED_FILES.includes(n) || GENERATED_DIRS.some(d => n.startsWith(d));
}

function isHighRisk(f) {
  const n = norm(f).toLowerCase();
  if (n.includes('migrations/') || n.endsWith('schema.prisma') || n.endsWith('.sql')) return true;
  return HIGH_RISK_KEYWORDS.some(k => n.includes(k));
}

function isScannable(f) {
  const n = norm(f);
  if (n.includes('node_modules/') || n.includes('/dist/') || n.includes('/.next/')) return false;
  return SCAN_PREFIXES.some(p => n.startsWith(p));
}

function main() {
  const files = getChangedFiles();
  if (files.length === 0) process.exit(0);

  const flavors = loadFlavors();
  const hasUniApp = flavors.has('uni-app');
  const violations = [];

  for (const f of files) {
    if (isGenerated(f)) {
      violations.push({
        rule: '生成文件手改',
        file: norm(f),
        msg: `[生成文件] ${norm(f)}：禁止直接手改，请修改源定义后重跑生成脚本`,
      });
    }
  }

  const codeFiles = files.filter(isScannable);
  for (const f of codeFiles) {
    const content = readFile(f);
    if (!content) continue;
    const n = norm(f);

    if ((f.endsWith('.ts') || f.endsWith('.tsx') || f.endsWith('.vue')) && /\bas\s+any\b/.test(content)) {
      violations.push({ rule: 'as-any', file: n, msg: `[TS类型] ${n}：检测到 \`as any\`，请使用精确类型或 Zod 收窄` });
    }

    if (f.endsWith('.vue') && !content.includes('<script setup lang="ts">')) {
      violations.push({ rule: 'script-setup-lang-ts', file: n, msg: `[Vue3] ${n}：应使用 <script setup lang="ts">` });
    }

    if (hasUniApp && (f.endsWith('.vue') || f.endsWith('.ts'))) {
      if (/uni\.request\s*\(/.test(content)) {
        violations.push({ rule: 'uni.request', file: n, msg: `[跨端请求] ${n}：禁止页面直连 uni.request` });
      }
      if (/(?<!\/\/.*)\b(?:window|document|localStorage)\b/.test(content) && !n.includes('nativeBridge')) {
        violations.push({ rule: '浏览器API未隔离', file: n, msg: `[跨端兼容] ${n}：检测到 window/document/localStorage，需条件编译隔离` });
      }
    }

    if (f.endsWith('.py') && /async\s+def\s+/.test(content) && /\b(?:requests\.(?:get|post|put|delete)|time\.sleep)\s*\(/.test(content)) {
      violations.push({
        rule: 'python-async-blocking',
        file: n,
        msg: `[Python异步阻塞] ${n}：检测到 async 文件中使用同步 requests/time.sleep，请改用 httpx.AsyncClient / asyncio.sleep`,
      });
    }
  }

  if (hasUniApp) {
    const pageFiles = codeFiles.filter(f => /(?:^|\/)(?:pages|subPackages)[\\/].*\.vue$/.test(norm(f)));
    if (pageFiles.length > 0 && !files.some(f => norm(f).endsWith('pages.config.ts'))) {
      violations.push({
        rule: '页面未配pages.config.ts',
        msg: `[uni-app路由] 新增/改动页面 ${pageFiles.length} 个，请确认是否需同步登记 pages.config.ts`,
      });
    }
  }

  const highRiskFiles = files.filter(isHighRisk);
  if (highRiskFiles.length > 0) {
    violations.push({
      rule: 'High Risk',
      detail: highRiskFiles.map(norm).join(','),
      msg: `[High Risk] 命中高风险模块（认证/支付/限流/SQL/迁移）：\n${highRiskFiles.map(f => `    - ${norm(f)}`).join('\n')}\n  交付时请标记 High Risk 并列出测试与人工复核重点。`,
    });
  }

  recordEvents('PostToolUse', violations.map(v => ({ rule: v.rule, file: v.file, detail: v.detail })));

  if (violations.length > 0) {
    console.warn('\n⚠️  AI Hook [PostToolUse] 质量检测提示：\n');
    for (const v of violations) console.warn(`  - ${v.msg}`);
  }
  process.exit(0);
}

main();
