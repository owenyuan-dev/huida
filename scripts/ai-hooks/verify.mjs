#!/usr/bin/env node
/**
 * verify.mjs — 提交前通用硬门禁
 *
 * 面向非 Claude 工具与 CI 的统一兜底：转发到 post-edit-check.mjs，
 * 执行明文密钥、手改生成物、未豁免破坏性 DDL 与可选契约漂移检查。
 *
 * 用法：
 *   node scripts/ai-hooks/verify.mjs
 *   node scripts/ai-hooks/verify.mjs --all   # CI：扫描全部已跟踪文件
 *   node scripts/ai-hooks/verify.mjs --strict-contract
 *   node scripts/ai-hooks/verify.mjs --warn-only
 */
import { spawnSync } from 'node:child_process';
import { dirname, join, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const CWD_ARG = process.argv.find(a => a.startsWith('--cwd='))?.slice('--cwd='.length);
const ROOT = CWD_ARG ? resolve(CWD_ARG) : resolve(join(__dirname, '..', '..'));
const FORWARDED = process.argv.slice(2).filter(a => !a.startsWith('--cwd='));
const CHECKER = join(__dirname, 'post-edit-check.mjs');

const result = spawnSync(process.execPath, [CHECKER, `--cwd=${ROOT}`, ...FORWARDED], {
  stdio: 'inherit',
});

if (result.error) {
  console.error(`✗ ai:verify 无法执行 post-edit-check: ${result.error.message}`);
  process.exit(2);
}

process.exit(result.status ?? 2);
