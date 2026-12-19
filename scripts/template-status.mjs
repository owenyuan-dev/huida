#!/usr/bin/env node
/**
 * template-status.mjs — 托管文件漂移与待合并检查
 *
 * 读取 .agents/.template-manifest.json 的 SHA-256 指纹，输出 clean / modified /
 * missing / pending-merge 四类状态。--outdated 仅关注需要处理的文件并以 exit 1 提醒。
 *
 * 用法：
 *   node scripts/template-status.mjs
 *   node scripts/template-status.mjs --json
 *   node scripts/template-status.mjs --outdated
 */
import { createHash } from 'node:crypto';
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
const MANIFEST_PATH = path.join(ROOT, '.agents', '.template-manifest.json');
const VERSION_PATH = path.join(ROOT, '.agents', '.template-version');
const JSON_OUT = process.argv.includes('--json');
const OUTDATED = process.argv.includes('--outdated');

function sha256(file) {
  return createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function fail(message, code = 1) {
  if (JSON_OUT) console.log(JSON.stringify({ ok: false, error: message }, null, 2));
  else console.error(`✗ ${message}`);
  process.exit(code);
}

if (!fs.existsSync(MANIFEST_PATH)) {
  fail('未找到 .agents/.template-manifest.json；该项目不是 agent-harness 生成项目，或清单被删除');
}

let manifest;
try {
  manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf-8'));
} catch (err) {
  fail(`manifest 解析失败: ${err.message}`);
}

const versionInfo = fs.existsSync(VERSION_PATH)
  ? (() => {
      try { return JSON.parse(fs.readFileSync(VERSION_PATH, 'utf-8')); } catch { return null; }
    })()
  : null;

const files = Object.entries(manifest.files || {}).map(([rel, expected]) => {
  const abs = path.join(ROOT, rel);
  let status = 'clean';
  if (fs.existsSync(`${abs}.template-new`)) status = 'pending-merge';
  else if (!fs.existsSync(abs)) status = 'missing';
  else if (sha256(abs) !== expected) status = 'modified';
  return { path: rel, status };
});

const attention = files.filter(f => f.status !== 'clean');
const summary = {
  total: files.length,
  clean: files.length - attention.length,
  modified: files.filter(f => f.status === 'modified').length,
  missing: files.filter(f => f.status === 'missing').length,
  pendingMerge: files.filter(f => f.status === 'pending-merge').length,
};

if (JSON_OUT) {
  console.log(JSON.stringify({
    ok: attention.length === 0,
    schemaVersion: manifest.schemaVersion ?? 1,
    template: manifest.template,
    version: manifest.version,
    generatedAt: manifest.generatedAt,
    installed: versionInfo,
    summary,
    files: OUTDATED ? attention : files,
  }, null, 2));
} else if (OUTDATED) {
  if (attention.length === 0) {
    console.log('✓ 托管文件与模板清单一致，无需合并');
  } else {
    console.log('=== 需要处理的托管文件 ===');
    for (const f of attention) console.log(`  ${f.status.padEnd(14)} ${f.path}`);
  }
} else {
  console.log(`=== 模板状态（v${manifest.version}，schema ${manifest.schemaVersion ?? 1}，${manifest.generatedAt}）===`);
  for (const f of files) console.log(`  ${f.status.padEnd(14)} ${f.path}`);
  console.log(`\n合计 ${summary.total}：clean ${summary.clean}，modified ${summary.modified}，missing ${summary.missing}，pending-merge ${summary.pendingMerge}`);
}

if (OUTDATED && attention.length > 0) process.exit(1);
