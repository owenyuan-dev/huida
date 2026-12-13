#!/usr/bin/env node
/**
 * pre-tool-guard.mjs — PreToolUse 危险操作硬拦截 Hook
 *
 * 在 Bash / Write / Edit 工具调用前拦截高危不可逆操作：
 *   - `rm -rf` 指向根目录、家目录、上级目录、`.git` 或当前目录通配（安全子目录如 `dist`/`node_modules` 放行）
 *   - `git push --force` / `-f`（任意分支）与 `git push --force-with-lease` 打向受保护主干
 *   - `git push` / `git reset --hard` 直指受保护主干（`main` / `master` / `develop` / `release`）
 *   - `git commit --no-verify`（禁止绕过提交门禁）与 `git clean -x`（连 ignored 文件一起清）
 *   - `npm` / `pnpm` / `yarn publish`（发包按键归人工）
 *   - `curl` / `wget` 管道直连 `sh`/`bash`/`zsh` 或 `iwr | iex`（供应链风险）
 *   - 写入 `.env.prod*` / `.env.production*`（排除 `.example` / `.template` 样板）
 *
 * 命中 → exit 2 阻断并记录到 metrics；未命中或 stdin 非法 JSON → exit 0 放行（不卡死正常调用）。
 */

import process from 'node:process';
import { recordEvent } from './lib/metrics.mjs';

function readStdin() {
  return new Promise((resolve) => {
    let data = '';
    if (process.stdin.isTTY) {
      resolve('');
      return;
    }
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (chunk) => {
      data += chunk;
    });
    process.stdin.on('end', () => resolve(data));
    setTimeout(() => resolve(data), 3000);
  });
}

const TRUNK = /(?:^|[\s/:])(?:main|master|develop|release)(?![\w-])/;
const PROD_ENV_FILE_RE = /(?:^|\/)\.env\.prod(?:uction)?(?:\.local)?$/i;
const PROD_ENV_CMD_RE = /(?:>|>>|\bcp\b|\bmv\b|\btee\b)[^|;&]*(?:^|[\s/'"`])\.env\.prod(?:uction)?(?:\.local)?(?:[\s'"`]|$)/i;

const BASH_BLOCK_RULES = [
  {
    rule: 'rm-rf 危险目标',
    re: /\brm\s+(?:-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)\b[^|;&]*(?:\s(?:\/|~|\.\.|\*|\.)\s*$|\s(?:\/|~|\.\.)\S*|\s\.git\b)/,
  },
  {
    rule: 'git push --force',
    re: /\bgit\s+push\b[^|;&]*\s(?:--force(?![\w-])|-f\b)/,
  },
  {
    rule: 'git push --force-with-lease 主干',
    re: /\bgit\s+push\b[^|;&]*--force-with-lease/,
    except: cmd => !TRUNK.test(cmd),
  },
  {
    rule: 'git push 受保护主干',
    re: /\bgit\s+push\b(?=[^|;&]*[\s/:](?:main|master|develop|release)(?![\w-]))/,
  },
  {
    rule: 'git reset --hard 受保护主干',
    re: /\bgit\s+reset\s+--hard\b(?=[^|;&]*[\s/:](?:main|master|develop|release)(?![\w-]))/,
  },
  {
    rule: 'git commit --no-verify',
    re: /\bgit\s+commit\b[^|;&]*--no-verify\b/,
  },
  {
    rule: 'git clean -x',
    re: /\bgit\s+clean\s+[^|;&]*-[a-zA-Z]*x/,
  },
  {
    rule: '包发布',
    re: /\b(?:npm|pnpm|yarn)\s+(?:run\s+)?publish(?![\w:-])/,
  },
  {
    rule: '管道执行远端脚本',
    re: /\b(?:curl|wget|iwr)\b[^|;&]*\|\s*(?:ba|z)?sh\b|\|\s*iex\b/,
  },
  {
    rule: '生产 env 写入',
    re: PROD_ENV_CMD_RE,
  },
];

function block(rule, detail) {
  recordEvent({ hook: 'PreToolUse', level: 'block', rule, detail: (detail || '').slice(0, 200) });
  console.error(`\n⛔ AI Hook [PreToolUse] 已阻断（${rule}）。`);
  if (detail) console.error(`  目标：${detail}`);
  console.error('该高危操作须由人工确认并手动执行；禁止 AI 绕过安全红线。');
  process.exit(2);
}

async function main() {
  const raw = await readStdin();
  let input;
  try {
    input = JSON.parse(raw);
  } catch {
    process.exit(0);
  }
  if (!input || typeof input !== 'object') process.exit(0);

  const toolInput = input.tool_input || input.toolInput || {};

  const command = typeof toolInput.command === 'string' ? toolInput.command : '';
  if (command) {
    for (const sub of command.split(/&&|\|\||;|\n/)) {
      const cmd = sub.trim();
      if (!cmd) continue;
      for (const r of BASH_BLOCK_RULES) {
        if (r.re.test(cmd)) {
          if (r.except && r.except(cmd)) continue;
          block(r.rule, cmd.slice(0, 120));
        }
      }
    }
  }

  const rawPath = typeof toolInput.file_path === 'string'
    ? toolInput.file_path
    : (typeof toolInput.path === 'string' ? toolInput.path : '');
  if (rawPath) {
    const normPath = rawPath.replace(/\\/g, '/');
    if (PROD_ENV_FILE_RE.test(normPath)) {
      block('生产 env 写入', normPath);
    }
  }

  process.exit(0);
}

main();
