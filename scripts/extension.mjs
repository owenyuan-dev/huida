#!/usr/bin/env node
/**
 * extension.mjs — 本地第三方扩展的校验、安装、列表与移除
 *
 * 扩展目录契约：
 *   extension.json  { name, version, description, skills?, rules? }
 *   skills/<name>/SKILL.md
 *   rules/*.md | *.mdc
 *
 * 安装只复制 Skills 与规则，不执行扩展中的任何脚本。
 *
 * 用法：
 *   node scripts/extension.mjs validate <dir> [--json]
 *   node scripts/extension.mjs add <dir> [--force] [--dry-run] [--json]
 *   node scripts/extension.mjs list [--json]
 *   node scripts/extension.mjs remove <name> [--dry-run]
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
const ARGS = process.argv.slice(2).filter(a => !a.startsWith('--cwd='));
const JSON_OUT = ARGS.includes('--json');
const FORCE = ARGS.includes('--force');
const DRY_RUN = ARGS.includes('--dry-run');
const COMMAND = ARGS[0];
const TARGET_ARG = ARGS[1];

const EXT_DIR = path.join(ROOT, '.agents', 'extensions');
const INSTALLED = path.join(EXT_DIR, 'installed.json');
const NAME_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;

function fail(message, code = 2) {
  if (JSON_OUT) console.log(JSON.stringify({ ok: false, error: message }, null, 2));
  else console.error(`✗ ${message}`);
  process.exit(code);
}

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, 'utf-8'));
}

function assertNoSymlinks(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isSymbolicLink()) throw new Error(`扩展包含符号链接: ${path.relative(dir, full)}`);
    if (entry.isDirectory()) assertNoSymlinks(full);
  }
}

function skillName(skillDir) {
  const raw = fs.readFileSync(path.join(skillDir, 'SKILL.md'), 'utf-8');
  const m = raw.match(/^name:\s*(\S+)/m);
  return m ? m[1].trim() : null;
}

function validateDir(dir) {
  const issues = [];
  const abs = path.resolve(dir);
  if (!fs.existsSync(abs) || !fs.statSync(abs).isDirectory()) return { issues: [`扩展目录不存在: ${dir}`] };
  const manifestPath = path.join(abs, 'extension.json');
  if (!fs.existsSync(manifestPath)) return { issues: ['缺少 extension.json'] };

  let manifest;
  try {
    manifest = readJson(manifestPath);
  } catch (err) {
    return { issues: [`extension.json 解析失败: ${err.message}`] };
  }
  if (!NAME_RE.test(manifest.name || '')) issues.push('name 必须是小写字母/数字/连字符，最长 64');
  if (!manifest.version) issues.push('缺少 version');
  if (!manifest.description) issues.push('缺少 description');

  try {
    assertNoSymlinks(abs);
  } catch (err) {
    issues.push(err.message);
  }

  const skillsRoot = path.join(abs, 'skills');
  const skills = Array.isArray(manifest.skills)
    ? manifest.skills
    : (fs.existsSync(skillsRoot)
      ? fs.readdirSync(skillsRoot, { withFileTypes: true }).filter(e => e.isDirectory()).map(e => `skills/${e.name}`).sort()
      : []);
  for (const rel of skills) {
    const skillDir = path.join(abs, rel);
    if (!fs.existsSync(path.join(skillDir, 'SKILL.md'))) {
      issues.push(`缺少 SKILL.md: ${rel}`);
      continue;
    }
    const expected = path.basename(rel);
    const actual = skillName(skillDir);
    if (actual !== expected) issues.push(`SKILL.md name "${actual}" 与目录 "${expected}" 不一致`);
  }

  const rulesRoot = path.join(abs, 'rules');
  const rules = Array.isArray(manifest.rules)
    ? manifest.rules
    : (fs.existsSync(rulesRoot)
      ? fs.readdirSync(rulesRoot).filter(f => /\.(md|mdc)$/i.test(f)).map(f => `rules/${f}`).sort()
      : []);
  for (const rel of rules) {
    if (!fs.existsSync(path.join(abs, rel))) issues.push(`规则文件不存在: ${rel}`);
  }

  return { issues, manifest, abs, skills, rules };
}

function loadInstalled() {
  if (!fs.existsSync(INSTALLED)) return { schemaVersion: 1, extensions: {} };
  try {
    return readJson(INSTALLED);
  } catch {
    return { schemaVersion: 1, extensions: {} };
  }
}

function saveInstalled(data) {
  fs.mkdirSync(EXT_DIR, { recursive: true });
  fs.writeFileSync(INSTALLED, JSON.stringify(data, null, 2) + '\n');
}

function copyDir(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, entry.name);
    const to = path.join(dst, entry.name);
    if (entry.isSymbolicLink()) throw new Error(`拒绝复制符号链接: ${entry.name}`);
    if (entry.isDirectory()) copyDir(from, to);
    else fs.copyFileSync(from, to);
  }
}

function cmdValidate() {
  if (!TARGET_ARG) fail('用法: extension validate <dir>');
  const result = validateDir(TARGET_ARG);
  if (JSON_OUT) console.log(JSON.stringify({ ok: result.issues.length === 0, ...result }, null, 2));
  else if (result.issues.length) {
    console.error('✗ 扩展校验失败：');
    for (const issue of result.issues) console.error(`  - ${issue}`);
  } else console.log(`✓ ${result.manifest.name}@${result.manifest.version} 校验通过`);
  if (result.issues.length) process.exit(2);
}

function cmdAdd() {
  if (!TARGET_ARG) fail('用法: extension add <dir>');
  const result = validateDir(TARGET_ARG);
  if (result.issues.length) {
    for (const issue of result.issues) console.error(`  - ${issue}`);
    fail('扩展校验失败，未安装');
  }
  const { manifest, abs, skills, rules } = result;
  const installed = loadInstalled();
  if (installed.extensions[manifest.name] && !FORCE) fail(`扩展已安装: ${manifest.name}（加 --force 覆盖）`);
  for (const rel of skills) {
    const skillNameValue = path.basename(rel);
    const dst = path.join(ROOT, '.agents', 'skills', skillNameValue);
    if (fs.existsSync(dst) && !FORCE) fail(`Skill 已存在: ${skillNameValue}（加 --force 覆盖）`);
  }

  const actions = [
    `copy ${path.relative(ROOT, abs)} -> .agents/extensions/${manifest.name}`,
    ...skills.map(rel => `copy ${rel} -> .agents/skills/${path.basename(rel)}`),
  ];
  if (DRY_RUN) {
    if (JSON_OUT) console.log(JSON.stringify({ ok: true, dryRun: true, actions }, null, 2));
    else actions.forEach(a => console.log(`  ${a}`));
    return;
  }

  const extTarget = path.join(EXT_DIR, manifest.name);
  fs.rmSync(extTarget, { recursive: true, force: true });
  copyDir(abs, extTarget);
  fs.mkdirSync(path.join(ROOT, '.agents', 'skills'), { recursive: true });
  for (const rel of skills) {
    const dst = path.join(ROOT, '.agents', 'skills', path.basename(rel));
    fs.rmSync(dst, { recursive: true, force: true });
    copyDir(path.join(abs, rel), dst);
  }
  installed.extensions[manifest.name] = {
    version: manifest.version,
    description: manifest.description,
    source: path.relative(ROOT, abs).split(path.sep).join('/'),
    installedAt: new Date().toISOString().slice(0, 10),
    skills: skills.map(rel => path.basename(rel)),
    rules,
  };
  saveInstalled(installed);
  if (JSON_OUT) console.log(JSON.stringify({ ok: true, installed: manifest.name, skills: skills.length }, null, 2));
  else console.log(`✓ 已安装 ${manifest.name}@${manifest.version}（${skills.length} 个 Skill）`);
}

function cmdList() {
  const installed = loadInstalled();
  const names = Object.keys(installed.extensions).sort();
  if (JSON_OUT) {
    console.log(JSON.stringify({ ok: true, extensions: names.map(name => ({ name, ...installed.extensions[name] })) }, null, 2));
    return;
  }
  console.log('=== 已安装扩展 ===');
  if (names.length === 0) console.log('  （无）');
  for (const name of names) {
    const e = installed.extensions[name];
    console.log(`  ${name}@${e.version}  skills=${(e.skills || []).length}  ${e.source}`);
  }
}

function cmdRemove() {
  if (!TARGET_ARG) fail('用法: extension remove <name>');
  const installed = loadInstalled();
  const entry = installed.extensions[TARGET_ARG];
  if (!entry) fail(`未安装扩展: ${TARGET_ARG}`);
  const targets = [
    path.join(EXT_DIR, TARGET_ARG),
    ...(entry.skills || []).map(skill => path.join(ROOT, '.agents', 'skills', skill)),
  ];
  if (DRY_RUN) {
    targets.forEach(t => console.log(`  remove ${path.relative(ROOT, t)}`));
    return;
  }
  for (const target of targets) fs.rmSync(target, { recursive: true, force: true });
  delete installed.extensions[TARGET_ARG];
  saveInstalled(installed);
  console.log(`✓ 已移除扩展 ${TARGET_ARG}`);
}

switch (COMMAND) {
  case 'validate':
    cmdValidate();
    break;
  case 'add':
    cmdAdd();
    break;
  case 'list':
    cmdList();
    break;
  case 'remove':
    cmdRemove();
    break;
  default:
    console.log(`用法:
  extension validate <dir> [--json]
  extension add <dir> [--force] [--dry-run] [--json]
  extension list [--json]
  extension remove <name> [--dry-run]`);
    process.exit(COMMAND ? 2 : 0);
}
