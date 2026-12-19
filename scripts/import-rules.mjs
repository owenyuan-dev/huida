#!/usr/bin/env node
/**
 * import-rules.mjs — 导入既有 AI 规则，或在工具格式之间转换
 *
 * 导入：
 *   node scripts/import-rules.mjs [--from=auto|claude|agents|cursor|copilot|codebuddy|trae]
 *   node scripts/import-rules.mjs --dry-run [--json] [--force]
 *
 * 转换（默认只输出到 stdout，加 --out 才写文件）：
 *   node scripts/import-rules.mjs convert --from=cursor --to=claude|agents|copilot|cursor
 *   node scripts/import-rules.mjs convert --from=auto --to=agents --out=AGENTS.md
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CWD_ARG = process.argv.find(a => a.startsWith('--cwd='))?.slice('--cwd='.length);
const IS_MOTHER_REPO = path.basename(path.dirname(__dirname)) === 'shared';
const ROOT = CWD_ARG
  ? path.resolve(CWD_ARG)
  : IS_MOTHER_REPO
    ? path.resolve(__dirname, '..', '..')
    : path.resolve(__dirname, '..');

const RAW_ARGS = process.argv.slice(2);
const JSON_OUT = RAW_ARGS.includes('--json');
const DRY_RUN = RAW_ARGS.includes('--dry-run');
const FORCE = RAW_ARGS.includes('--force');
const ARGS = RAW_ARGS.filter(a => !a.startsWith('--cwd='));
const COMMAND = ARGS[0] === 'convert' ? 'convert' : 'import';
const FROM = (ARGS.find(a => a.startsWith('--from='))?.slice('--from='.length)) || 'auto';
const TO = ARGS.find(a => a.startsWith('--to='))?.slice('--to='.length);
const OUT = ARGS.find(a => a.startsWith('--out='))?.slice('--out='.length);

const SOURCE_PATHS = {
  claude: ['CLAUDE.md'],
  agents: ['AGENTS.md'],
  cursor: ['.cursorrules', '.cursor/rules'],
  copilot: ['.github/copilot-instructions.md'],
  codebuddy: ['.codebuddy/rules'],
  trae: ['.trae/rules'],
};

function fail(message, code = 2) {
  if (JSON_OUT) console.log(JSON.stringify({ ok: false, error: message }, null, 2));
  else console.error(`✗ ${message}`);
  process.exit(code);
}

function listRuleFiles(entry) {
  const abs = path.join(ROOT, entry);
  if (!fs.existsSync(abs)) return [];
  if (fs.statSync(abs).isFile()) return [entry];
  return fs.readdirSync(abs, { withFileTypes: true })
    .filter(e => e.isFile() && /\.(md|mdc)$/i.test(e.name))
    .map(e => path.posix.join(entry, e.name))
    .sort();
}

function collect(source) {
  const entries = SOURCE_PATHS[source] || [];
  const files = entries.flatMap(listRuleFiles);
  return {
    source,
    files: files.map(rel => ({
      path: rel,
      content: fs.readFileSync(path.join(ROOT, rel), 'utf-8'),
    })),
  };
}

function selectedSources() {
  if (FROM === 'auto') {
    return Object.keys(SOURCE_PATHS).filter(s => s !== 'agents' && collect(s).files.length > 0);
  }
  if (!SOURCE_PATHS[FROM]) fail(`未知来源: ${FROM}（可选: ${Object.keys(SOURCE_PATHS).join(', ')}, auto）`);
  return [FROM];
}

function stripFrontmatter(content) {
  return content.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, '');
}

function importRules() {
  const sources = selectedSources().map(collect);
  const totalFiles = sources.reduce((n, s) => n + s.files.length, 0);
  if (totalFiles === 0) fail('未找到可导入的规则文件（CLAUDE.md / AGENTS.md / Cursor / Copilot / CodeBuddy / Trae）', 1);

  const target = path.join(ROOT, '.agents', 'project', 'imported-rules.md');
  const body = sources.map(s => [
    `## 来源：${s.source}`,
    '',
    ...s.files.flatMap(f => [`### ${f.path}`, '', f.content.trim(), '']),
  ].join('\n')).join('\n');
  const rendered = `# 导入的既有 AI 规则

> 由 \`ai:import\` 生成于 ${new Date().toISOString().slice(0, 10)}。请人工审阅后合并到 \`conventions.md\`，不要直接作为最终事实源。

${body}`;

  const summary = sources.map(s => ({
    source: s.source,
    files: s.files.map(f => f.path),
    bytes: s.files.reduce((n, f) => n + Buffer.byteLength(f.content, 'utf-8'), 0),
  }));

  if (DRY_RUN) {
    if (JSON_OUT) console.log(JSON.stringify({ ok: true, dryRun: true, target: '.agents/project/imported-rules.md', sources: summary }, null, 2));
    else {
      console.log('=== 可导入规则 ===');
      for (const s of summary) console.log(`  ${s.source}: ${s.files.length} 个文件 / ${s.bytes} bytes`);
      console.log(`  目标: .agents/project/imported-rules.md（dry-run，不写盘）`);
    }
    return;
  }

  if (fs.existsSync(target) && !FORCE) {
    if (JSON_OUT) console.log(JSON.stringify({ ok: true, skipped: true, target: '.agents/project/imported-rules.md', sources: summary }, null, 2));
    else console.log('✓ .agents/project/imported-rules.md 已存在，跳过（加 --force 覆盖）');
    return;
  }

  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, rendered, 'utf-8');
  if (JSON_OUT) console.log(JSON.stringify({ ok: true, written: true, target: '.agents/project/imported-rules.md', sources: summary }, null, 2));
  else console.log(`✓ 已导入 ${totalFiles} 个规则文件到 .agents/project/imported-rules.md`);
}

function convert() {
  if (!TO || !['claude', 'agents', 'copilot', 'cursor'].includes(TO)) {
    fail('用法: convert --from=<source> --to=claude|agents|copilot|cursor [--out=path]');
  }
  const sources = selectedSources().map(collect);
  const totalFiles = sources.reduce((n, s) => n + s.files.length, 0);
  if (totalFiles === 0) fail('未找到可转换的规则文件', 1);

  const body = sources.flatMap(s => s.files)
    .map(f => stripFrontmatter(f.content).trim())
    .filter(Boolean)
    .join('\n\n---\n\n');
  const header = {
    claude: '# CLAUDE.md',
    agents: '# AGENTS.md',
    copilot: '# GitHub Copilot Instructions',
    cursor: '---\ndescription: Imported rules\nalwaysApply: true\n---\n\n# Imported Cursor Rules',
  }[TO];
  const rendered = `${header}\n\n> Converted by \`ai:convert\` from ${FROM}.\n\n${body}\n`;

  if (!OUT) {
    process.stdout.write(rendered);
    return;
  }
  const outPath = path.isAbsolute(OUT) ? OUT : path.join(ROOT, OUT);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, rendered, 'utf-8');
  console.log(`✓ 已写入 ${path.relative(ROOT, outPath)}`);
}

if (COMMAND === 'convert') convert();
else importRules();
