#!/usr/bin/env node
/**
 * contract-sync.mjs — 契约副本同步器（锚版本 → 生成副本 → 重放比对）
 *
 * 来自生产项目验证的契约治理机制，去掉项目耦合后通用化：
 *   - 后端契约仓为唯一真源，前端仓库只保留生成副本（禁手改）
 *   - 用 git show <ref>:<path> 读取真源，不要求后端工作区检出对应分支
 *   - MANIFEST 记录锚 ref / commit / commitDate + 逐文件 sha256
 *   - --check 按 MANIFEST 锚重新生成并与工作区逐字节比对，漂移 exit 1
 *   - 解析 / git 失败 exit 2，禁止静默跳过；--soft 在无后端仓时降级为 sha256 完整性校验
 *   - --check 且未启用（无配置 / 无 MANIFEST）时软跳过 exit 0；--strict 强制视为失败
 *
 * 用法：
 *   node scripts/contract-sync.mjs                       # 同步（默认）
 *   node scripts/contract-sync.mjs --check               # 重放比对（未启用则跳过）
 *   node scripts/contract-sync.mjs --check --strict      # 未启用也算失败
 *   node scripts/contract-sync.mjs --check --soft        # 无后端仓时降级校验
 *   node scripts/contract-sync.mjs --ref <tag|sha>       # 显式钉版本
 *   node scripts/contract-sync.mjs --backend <path>      # 覆盖后端仓路径
 *   node scripts/contract-sync.mjs --json
 *
 * 配置：scripts/contract-sync.manifest.json
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const ROOT = process.cwd();
const SELF = resolve(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flag = n => args.includes(`--${n}`);
const val = n => { const i = args.indexOf(`--${n}`); return i !== -1 ? args[i + 1] : null; };

const CONFIG = val('config') || 'scripts/contract-sync.manifest.json';
const CHECK = flag('check');
const SOFT = flag('soft');
const STRICT = flag('strict');
const JSON_OUT = flag('json');
const REF_ARG = val('ref');
const BACKEND_ARG = val('backend');

function fail(msg, code = 2) {
  console.error(`[contract-sync] ${msg}`);
  process.exit(code);
}

function git(backend, gitArgs, binary = false) {
  try {
    return execFileSync('git', ['-C', backend, ...gitArgs], {
      encoding: binary ? null : 'utf-8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  } catch (e) {
    fail(`git ${gitArgs.join(' ')} 失败：${(e.stderr || '').toString().trim() || e.message}`, 2);
  }
}

function sha256(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

function readCfg() {
  const p = resolve(ROOT, CONFIG);
  if (!existsSync(p)) {
    if (CHECK && !STRICT) return null; // 未启用契约同步：--check 软跳过
    fail(`配置不存在: ${CONFIG}`, 2);
  }
  try { return JSON.parse(readFileSync(p, 'utf-8')); }
  catch (e) { fail(`配置解析失败: ${e.message}`, 2); }
}

function resolveRef(cfg, backend) {
  if (REF_ARG) return REF_ARG;
  if (cfg.anchor?.ref) return cfg.anchor.ref;
  const pattern = cfg.anchor?.tagPattern || 'contract-*';
  try {
    const tags = execFileSync('git', ['-C', backend, 'tag', '--list', pattern, '--sort=-creatordate'], { encoding: 'utf-8' })
      .trim().split('\n').filter(Boolean);
    if (tags.length) return tags[0];
  } catch { /* 无 tag 时回退 HEAD */ }
  return cfg.anchor?.branch || 'HEAD';
}

function anchorInfo(backend, ref) {
  const commit = git(backend, ['rev-parse', ref]).trim();
  const date = git(backend, ['log', '-1', '--format=%cI', ref]).trim();
  const branch = git(backend, ['rev-parse', '--abbrev-ref', ref]).trim();
  return { ref, commit, branch, commitDate: date };
}

function readFromBackend(backend, ref, src) {
  return git(backend, ['show', `${ref}:${src}`], true);
}

function fileRows(cfg, backend, ref) {
  const files = cfg.files || [];
  if (!files.length) fail('配置 files 为空：请登记需要同步的契约文件', 2);
  return files.map(f => {
    const buf = readFromBackend(backend, ref, f.src);
    return { src: f.src, dest: f.dest, sha256: sha256(buf), size: buf.length, buf };
  });
}

const cfg = readCfg();
if (!cfg) {
  console.log(`[contract-sync] 未启用契约同步（配置 ${CONFIG} 不存在），跳过；--strict 可强制失败。`);
  process.exit(0);
}
const backend = resolve(ROOT, BACKEND_ARG || process.env.BACKEND_REPO || cfg.backendRepo || '');
const backendOk = existsSync(join(backend, '.git')) || existsSync(backend);
const manifestPath = resolve(ROOT, cfg.manifestOut || 'contracts/MANIFEST.json');

// ---- 同步模式 ----
if (!CHECK) {
  if (!backendOk) fail(`后端契约仓不存在: ${backend}`, 2);
  const ref = resolveRef(cfg, backend);
  const info = anchorInfo(backend, ref);
  const rows = fileRows(cfg, backend, ref);

  for (const r of rows) {
    const dest = resolve(ROOT, r.dest);
    mkdirSync(dirname(dest), { recursive: true });
    writeFileSync(dest, r.buf);
  }
  const manifest = {
    version: 1,
    backend: info,
    note: '本文件由 contract-sync.mjs 生成。契约副本禁手改，改动真源后重跑同步。',
    files: rows.map(({ buf, ...meta }) => meta),
  };
  mkdirSync(dirname(manifestPath), { recursive: true });
  writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');

  if (JSON_OUT) console.log(JSON.stringify(manifest, null, 2));
  else {
    console.log(`=== 契约同步完成（锚 ${info.ref} @ ${info.commit.slice(0, 8)}）===`);
    for (const r of rows) console.log(`  ${r.src} -> ${r.dest} (${r.size}B)`);
    console.log(`  MANIFEST: ${cfg.manifestOut}`);
  }
  process.exit(0);
}

// ---- 重放比对模式 ----
if (!existsSync(manifestPath)) {
  if (!STRICT) {
    console.log(`[contract-sync] 未启用契约同步（MANIFEST ${cfg.manifestOut || 'contracts/MANIFEST.json'} 不存在），跳过；--strict 可强制失败。`);
    process.exit(0);
  }
  fail(`MANIFEST 不存在: ${cfg.manifestOut || 'contracts/MANIFEST.json'}；先跑同步`, 2);
}
let manifest;
try { manifest = JSON.parse(readFileSync(manifestPath, 'utf-8')); }
catch (e) { fail(`MANIFEST 解析失败: ${e.message}`, 2); }

const results = [];
let drift = 0;

if (!backendOk) {
  // 降级：只校验工作区副本与 MANIFEST sha256 一致
  if (!SOFT) fail(`后端契约仓不可用: ${backend}（如需仅校验副本完整性请加 --soft）`, 2);
  for (const f of manifest.files || []) {
    const dest = resolve(ROOT, f.dest);
    let state = 'ok';
    if (!existsSync(dest)) state = 'missing';
    else if (sha256(readFileSync(dest)) !== f.sha256) state = 'drift';
    if (state !== 'ok') drift++;
    results.push({ dest: f.dest, state });
  }
} else {
  const ref = REF_ARG || manifest.backend?.ref;
  if (!ref) fail('MANIFEST 缺 backend.ref，且未指定 --ref', 2);
  for (const f of manifest.files || []) {
    const dest = resolve(ROOT, f.dest);
    let state = 'ok';
    if (!existsSync(dest)) state = 'missing';
    else {
      const expected = readFromBackend(backend, ref, f.src);
      const actual = readFileSync(dest);
      if (sha256(expected) !== sha256(actual) || !expected.equals(actual)) state = 'drift';
    }
    if (state !== 'ok') drift++;
    results.push({ src: f.src, dest: f.dest, state });
  }
}

if (JSON_OUT) console.log(JSON.stringify({ anchor: manifest.backend, results, drift }, null, 2));
else {
  console.log('=== 契约重放比对 ===');
  for (const r of results) console.log(`  ${r.state === 'ok' ? '✓' : '✗'} ${r.dest} (${r.state})`);
  console.log(`\n共 ${results.length} 个文件，漂移 ${drift} 个。`);
}

if (drift) fail(`fail loud: ${drift} 个契约副本漂移，请改真源后重跑同步（或修正手改）`, 1);
console.log('[contract-sync] ✓ 契约副本与锚版本一致。');
