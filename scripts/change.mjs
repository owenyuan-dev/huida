#!/usr/bin/env node
/**
 * change.mjs — 轻量变更单生命周期（new / validate / archive / list）
 *
 * 变更目录：.agents/changes/<slug>/{proposal.md,tasks.md}
 * 归档目录：.agents/changes/archive/YYYY-MM-DD_<slug>/
 *
 * 用法：
 *   node scripts/change.mjs new <slug>
 *   node scripts/change.mjs new <slug> --full   # 追加 design.md + specs/
 *   node scripts/change.mjs validate [<slug>|--all] [--json]
 *   node scripts/change.mjs archive <slug>
 *   node scripts/change.mjs list [--json]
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
const CHANGES_DIR = path.join(ROOT, '.agents', 'changes');
const ARCHIVE_DIR = path.join(CHANGES_DIR, 'archive');
const JSON_OUT = process.argv.includes('--json');
const ARGS = process.argv.slice(2).filter(a => a !== '--json' && !a.startsWith('--cwd='));
const COMMAND = ARGS[0];
const SLUG = ARGS[1];
const FULL = ARGS.includes('--full');

const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const REQUIRED_PROPOSAL_SECTIONS = [
  ['## 背景', /^##\s+背景/m],
  ['## 目标', /^##\s+目标/m],
  ['## 不做（No-Go）', /^##\s+不做/m],
  ['## 风险', /^##\s+风险/m],
];

function fail(message, code = 2) {
  console.error(`✗ ${message}`);
  process.exit(code);
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function isChangeDir(name) {
  if (name === 'archive' || name.startsWith('.')) return false;
  const dir = path.join(CHANGES_DIR, name);
  return fs.existsSync(dir) && fs.statSync(dir).isDirectory();
}

function activeSlugs() {
  if (!fs.existsSync(CHANGES_DIR)) return [];
  return fs.readdirSync(CHANGES_DIR).filter(isChangeDir).sort();
}

function archivedSlugs() {
  if (!fs.existsSync(ARCHIVE_DIR)) return [];
  return fs.readdirSync(ARCHIVE_DIR, { withFileTypes: true })
    .filter(e => e.isDirectory())
    .map(e => e.name)
    .sort();
}

function readIfExists(file) {
  return fs.existsSync(file) ? fs.readFileSync(file, 'utf-8') : '';
}

function validateOne(slug, { requireChecked = false } = {}) {
  const dir = path.join(CHANGES_DIR, slug);
  const issues = [];
  if (!fs.existsSync(dir)) return [`变更目录不存在: .agents/changes/${slug}`];

  const proposal = readIfExists(path.join(dir, 'proposal.md'));
  const tasks = readIfExists(path.join(dir, 'tasks.md'));
  const design = readIfExists(path.join(dir, 'design.md'));
  const specsDir = path.join(dir, 'specs');
  const specFiles = fs.existsSync(specsDir)
    ? fs.readdirSync(specsDir, { withFileTypes: true })
      .filter(e => e.isFile() && e.name.endsWith('.md'))
      .map(e => path.join(specsDir, e.name))
    : [];
  if (!proposal) issues.push('缺少 proposal.md');
  if (!tasks) issues.push('缺少 tasks.md');

  for (const [label, re] of REQUIRED_PROPOSAL_SECTIONS) {
    if (proposal && !re.test(proposal)) issues.push(`proposal.md 缺少章节: ${label}`);
  }
  if (tasks && !/^##\s+验收/m.test(tasks)) issues.push('tasks.md 缺少章节: ## 验收');
  if (tasks && !/^\s*-\s+\[[ xX]\]/m.test(tasks)) issues.push('tasks.md 至少需要一条可勾选任务');
  if (tasks && !/Verify\s*[:：]/i.test(tasks)) issues.push('tasks.md 至少需要一条 Verify 命令');
  if (design) {
    if (!/^##\s+方案/m.test(design)) issues.push('design.md 缺少章节: ## 方案');
    if (!/^##\s+风险/m.test(design)) issues.push('design.md 缺少章节: ## 风险');
  }
  for (const file of specFiles) {
    const rel = path.relative(dir, file);
    const content = readIfExists(file);
    const hasDelta = /^##\s+(ADDED|MODIFIED|REMOVED)\b/im.test(content);
    const hasRequirement = /^###\s+Requirement\s*:/im.test(content);
    if (!hasDelta) issues.push(`${rel} 缺少 ADDED / MODIFIED / REMOVED 增量章节`);
    if (!hasRequirement) issues.push(`${rel} 缺少 ### Requirement: 条目`);
  }
  if (/\bTBD\b|\bTODO\b/.test([proposal, tasks, design, ...specFiles.map(readIfExists)].join('\n'))) {
    issues.push('仍存在 TBD/TODO 占位符');
  }
  if (requireChecked && /^\s*-\s+\[ \]/m.test(tasks)) issues.push('仍有未完成任务，不能归档');

  return issues;
}

function cmdNew() {
  if (!SLUG || !SLUG_RE.test(SLUG)) fail('用法: change new <slug>（小写字母/数字/连字符，最长 64）');
  const dir = path.join(CHANGES_DIR, SLUG);
  if (fs.existsSync(dir)) fail(`变更目录已存在: .agents/changes/${SLUG}`);
  ensureDir(dir);
  fs.writeFileSync(path.join(dir, 'proposal.md'), `# ${SLUG} — 变更提案

## 背景
TBD

## 目标
TBD

## 不做（No-Go）
TBD

## 风险
TBD

## 方案
TBD
`);
  fs.writeFileSync(path.join(dir, 'tasks.md'), `# ${SLUG} — 任务清单

## 任务
- [ ] 拆分第一个可独立验收的微任务
  Verify: \`<command>\`

## 验收
- [ ] 验收标准
  Verify: \`<command>\`
`);
  if (FULL) {
    fs.writeFileSync(path.join(dir, 'design.md'), `# ${SLUG} — 技术设计

## 方案
TBD

## 取舍
TBD

## 风险
TBD
`);
    fs.mkdirSync(path.join(dir, 'specs'), { recursive: true });
    fs.writeFileSync(path.join(dir, 'specs', 'requirements.md'), `# ${SLUG} — 需求增量

## ADDED Requirements

### Requirement: TBD
TBD

## MODIFIED Requirements

## REMOVED Requirements
`);
  }
  console.log(`✓ 已创建 .agents/changes/${SLUG}/（proposal.md + tasks.md${FULL ? ' + design.md + specs/' : ''}）`);
}

function cmdValidate() {
  const all = ARGS.includes('--all') || !SLUG;
  const targets = all ? activeSlugs() : [SLUG];
  if (!all && (!SLUG || !SLUG_RE.test(SLUG))) fail('用法: change validate <slug> | --all');
  if (targets.length === 0) {
    if (JSON_OUT) console.log(JSON.stringify({ ok: true, changes: [] }, null, 2));
    else console.log('✓ 无进行中的变更单');
    return;
  }

  const report = targets.map(slug => ({ slug, issues: validateOne(slug) }));
  const failed = report.filter(r => r.issues.length > 0);
  if (JSON_OUT) {
    console.log(JSON.stringify({ ok: failed.length === 0, changes: report }, null, 2));
  } else {
    for (const r of report) {
      if (r.issues.length === 0) {
        console.log(`✓ ${r.slug}`);
        continue;
      }
      console.error(`✗ ${r.slug}`);
      for (const issue of r.issues) console.error(`  - ${issue}`);
    }
  }
  if (failed.length > 0) process.exit(2);
}

function updateArchiveIndex(date, slug) {
  ensureDir(ARCHIVE_DIR);
  const indexPath = path.join(ARCHIVE_DIR, 'INDEX.md');
  if (!fs.existsSync(indexPath)) {
    fs.writeFileSync(indexPath, '# 变更归档索引\n\n| 日期 | 变更 | 提案 |\n| :--- | :--- | :--- |\n');
  }
  const prev = fs.readFileSync(indexPath, 'utf-8');
  const suffix = prev.endsWith('\n') ? '' : '\n';
  fs.appendFileSync(indexPath, `${suffix}| ${date} | ${slug} | [proposal](./${date}_${slug}/proposal.md) |\n`);
}

function cmdArchive() {
  if (!SLUG || !SLUG_RE.test(SLUG)) fail('用法: change archive <slug>');
  const issues = validateOne(SLUG, { requireChecked: true });
  if (issues.length > 0) {
    console.error(`✗ 无法归档 ${SLUG}：`);
    for (const issue of issues) console.error(`  - ${issue}`);
    process.exit(2);
  }
  const date = new Date().toISOString().slice(0, 10);
  const target = path.join(ARCHIVE_DIR, `${date}_${SLUG}`);
  if (fs.existsSync(target)) fail(`归档目录已存在: ${path.relative(ROOT, target)}`);
  ensureDir(ARCHIVE_DIR);
  fs.renameSync(path.join(CHANGES_DIR, SLUG), target);
  updateArchiveIndex(date, SLUG);
  console.log(`✓ 已归档到 ${path.relative(ROOT, target)}，并更新 archive/INDEX.md`);
}

function cmdList() {
  const active = activeSlugs();
  const archived = archivedSlugs();
  if (JSON_OUT) {
    console.log(JSON.stringify({ active, archived }, null, 2));
    return;
  }
  console.log('=== 进行中的变更单 ===');
  if (active.length === 0) console.log('  （无）');
  for (const slug of active) console.log(`  - ${slug}`);
  console.log('\n=== 已归档 ===');
  if (archived.length === 0) console.log('  （无）');
  for (const slug of archived) console.log(`  - ${slug}`);
}

switch (COMMAND) {
  case 'new':
    cmdNew();
    break;
  case 'validate':
    cmdValidate();
    break;
  case 'archive':
    cmdArchive();
    break;
  case 'list':
    cmdList();
    break;
  default:
    console.log(`用法:
  change new <slug>
  change new <slug> --full
  change validate [<slug>|--all] [--json]
  change archive <slug>
  change list [--json]`);
    process.exit(COMMAND ? 2 : 0);
}
