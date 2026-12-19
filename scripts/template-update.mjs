#!/usr/bin/env node
/**
 * template-update.mjs — 从上游 agent-harness 更新当前项目
 *
 * 默认执行：npx -y github:owenyuan-dev/agent-harness <project> --upgrade --yes
 * 通过 --source 或 AI_TEMPLATE_SOURCE 可切换到 fork / 本地源。
 *
 * 用法：
 *   node scripts/template-update.mjs
 *   node scripts/template-update.mjs --check      # 仅检查本地漂移
 *   node scripts/template-update.mjs --dry-run    # 预览升级
 *   node scripts/template-update.mjs --print-command
 */
import { spawnSync } from 'node:child_process';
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
const CHECK = ARGS.includes('--check');
const DRY_RUN = ARGS.includes('--dry-run');
const PRINT_COMMAND = ARGS.includes('--print-command');
const SOURCE = ARGS.find(a => a.startsWith('--source='))?.slice('--source='.length)
  || process.env.AI_TEMPLATE_SOURCE
  || 'github:owenyuan-dev/agent-harness';

if (CHECK) {
  const statusScript = path.join(__dirname, 'template-status.mjs');
  const result = spawnSync(process.execPath, [statusScript, `--cwd=${ROOT}`, '--outdated'], {
    stdio: 'inherit',
  });
  process.exit(result.status ?? 1);
}

const npxArgs = ['-y', SOURCE, ROOT, '--upgrade', '--yes'];
if (DRY_RUN) npxArgs.push('--dry-run');
const npx = process.platform === 'win32' ? 'npx.cmd' : 'npx';

if (PRINT_COMMAND) {
  console.log(`${npx} ${npxArgs.join(' ')}`);
  process.exit(0);
}

const result = spawnSync(npx, npxArgs, { stdio: 'inherit' });
if (result.error) {
  console.error(`✗ 无法启动 npx: ${result.error.message}`);
  process.exit(1);
}
process.exit(result.status ?? 1);
