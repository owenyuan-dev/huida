#!/usr/bin/env node
/**
 * check-ai-rules.mjs — AI 规则与 AGENTS.md 文本防漂移检查（多技术栈通用版）
 *
 * 检查三类硬性漂移：
 *   1. 反引号内的仓库相对路径是否真实存在（`.agents/` `src/` `apps/` `packages/` `scripts/` 等）
 *   2. 反引号内的 `pnpm <script>` 是否在根 package.json scripts 中有定义（若存在 package.json）
 *   3. `> 最后校准：YYYY-MM-DD` 是否超过 180 天未更新
 *
 * 权威源约定：以根 `AGENTS.md` + `.agents/` 为主（不再强依赖 `CLAUDE.md`）。
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ROOT = process.cwd();
const STALE_DAYS = 180;
const PNPM_BUILTINS = new Set([
  'add', 'audit', 'dlx', 'exec', 'i', 'install', 'list', 'outdated',
  'publish', 'remove', 'rm', 'run', 'store', 'update', 'why', '-r', '-C', '--dir', '--filter',
]);

const TARGETS = [
  'AGENTS.md',
  '.codebuddy/rules',
  '.agents/workflows',
  '.agents/project',
  '.agents/changes',
  '.agents/templates',
];

const ROOT_PREFIXES = [
  '.agents/',
  '.codebuddy/',
  '.claude/',
  '.cursor/',
  '.trae/',
  'apps/',
  'packages/',
  'server/',
  'web/',
  'mcp_server/',
  'gateway-java/',
  'docs-site/',
  'eval/',
  'infra/',
  'prisma/',
  'drizzle/',
  'config/',
  'docs/',
  'scripts/',
  'src/',
  'tests/',
];

const CHECK_EXT = new Set([
  '.md', '.mdc', '.mjs', '.js', '.ts', '.tsx', '.jsx', '.vue', '.nvue',
  '.py', '.java', '.sql', '.prisma', '.json', '.toml', '.yml', '.yaml', '.sh', '.css', '.scss',
]);

function walk(target, out = []) {
  const abs = path.join(ROOT, target);
  if (!fs.existsSync(abs)) return out;
  const stat = fs.statSync(abs);
  if (stat.isFile()) {
    if (/\.(md|mdc)$/.test(target)) out.push(target);
    return out;
  }
  for (const entry of fs.readdirSync(abs, { withFileTypes: true })) {
    const rel = `${target}/${entry.name}`.replace(/\\/g, '/');
    if (entry.isDirectory()) {
      if (['node_modules', 'archive', '.git', 'dist', '.next'].includes(entry.name)) continue;
      walk(rel, out);
    } else if (/\.(md|mdc)$/.test(entry.name)) {
      out.push(rel);
    }
  }
  return out;
}

function loadAllowlist() {
  const file = path.join(ROOT, 'scripts/ai-rules-allowlist.json');
  if (!fs.existsSync(file)) return { paths: [], scripts: [] };
  try {
    const data = JSON.parse(fs.readFileSync(file, 'utf8'));
    return { paths: data.paths ?? [], scripts: data.scripts ?? [] };
  } catch {
    return { paths: [], scripts: [] };
  }
}

function looksLikeRepoPath(token) {
  if (!token.includes('/')) return false;
  if (/^https?:/i.test(token) || token.startsWith('//')) return false;
  if (/[*<>|{}()[\]$`\\]/.test(token) || token.includes('...')) return false;
  if (/xxx|Xxx|XXX|example/i.test(token)) return false;
  if (token.startsWith('@/') || token.startsWith('~/') || token.startsWith('/')) return false;
  const normalized = token.replace(/^\.\//, '');
  const ext = path.extname(normalized.replace(/\/$/, ''));
  if (!ROOT_PREFIXES.some(prefix => normalized.startsWith(prefix))) return false;
  return CHECK_EXT.has(ext) || normalized.endsWith('/');
}

function normalizeToken(raw) {
  let token = raw.trim().replace(/[),.;:：，。；]+$/g, '');
  token = token.split('#')[0].split('?')[0];
  const lineRef = token.match(/^(.*?)(?::\d+(?:-\d+)?)$/);
  if (lineRef) token = lineRef[1];
  return token.replace(/\\/g, '/').replace(/^\.\//, '');
}

function existsInRepo(rel) {
  const abs = path.join(ROOT, rel);
  if (!fs.existsSync(abs)) return false;
  return rel.endsWith('/') ? fs.statSync(abs).isDirectory() : fs.statSync(abs).isFile();
}

function getPackageScripts() {
  const pkgPath = path.join(ROOT, 'package.json');
  if (!fs.existsSync(pkgPath)) return null;
  const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
  return new Set(Object.keys(pkg.scripts ?? {}));
}

function main() {
  // 母仓使用 shared/ 而非 .agents/；本巡检只针对 init 后的目标项目
  if (!fs.existsSync(path.join(ROOT, '.agents')) && fs.existsSync(path.join(ROOT, 'shared', 'AGENTS.md'))) {
    console.log('[check:rules] 母仓模式：路径巡检针对生成项目，跳过。');
    return;
  }
  const allow = loadAllowlist();
  // 脚手架模式：新接入项目的 .agents/project 尚未按实际重写，路径 / 脚本引用先按 warning 提示；
  // 删除 .agents/.scaffold 后自动转为硬门禁。
  const scaffold = process.argv.includes('--scaffold') || fs.existsSync(path.join(ROOT, '.agents', '.scaffold'));
  const ctx = {
    now: Date.now(),
    allowPaths: new Set(allow.paths),
    allowScripts: new Set(allow.scripts),
    packageScripts: getPackageScripts(),
    errors: [],
    warnings: [],
    scaffold,
  };

  const files = [...new Set(TARGETS.flatMap(t => walk(t)))];
  let inlineCount = 0;

  for (const rel of files) {
    const content = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    inlineCount += (content.match(/`[^`\n]+`/g) ?? []).length;

    for (const match of content.matchAll(/`([^`\n]+)`/g)) {
      const token = normalizeToken(match[1]);
      if (!looksLikeRepoPath(token) || ctx.allowPaths.has(token)) continue;
      if (!existsInRepo(token)) {
        (ctx.scaffold ? ctx.warnings : ctx.errors).push(`${rel}: 路径不存在 \`${token}\``);
      }
    }

    if (ctx.packageScripts) {
      for (const match of content.matchAll(/`pnpm\s+([a-z0-9][\w:-]*)/gi)) {
        const script = match[1];
        if (script.endsWith(':') || PNPM_BUILTINS.has(script) || ctx.allowScripts.has(script)) continue;
        if (!ctx.packageScripts.has(script)) {
          (ctx.scaffold ? ctx.warnings : ctx.errors).push(`${rel}: pnpm 脚本不存在 \`pnpm ${script}\`（根 package.json 未定义）`);
        }
      }
    }

    const calib = content.match(/最后校准[：:]\s*(\d{4}-\d{2}-\d{2})/);
    if (calib) {
      const days = Math.floor((ctx.now - new Date(calib[1]).getTime()) / 86400000);
      if (days > STALE_DAYS) {
        ctx.warnings.push(`${rel}: 最后校准 ${calib[1]}，已超 ${days} 天（>${STALE_DAYS}）`);
      }
    }
  }

  for (const w of ctx.warnings) console.warn(`[warn] ${w}`);
  for (const e of ctx.errors) console.error(`[error] ${e}`);
  console.log(`[check:rules] 扫描 ${files.length} 个文件 / ${inlineCount} 处行内引用，errors=${ctx.errors.length} warnings=${ctx.warnings.length}${ctx.scaffold ? '（脚手架模式：删除 .agents/.scaffold 转硬门禁）' : ''}`);
  if (ctx.errors.length > 0) process.exitCode = 1;
}

main();
