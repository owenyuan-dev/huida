#!/usr/bin/env node
/**
 * scan-sensitive.mjs — UserPromptSubmit Hook
 *
 * 读取 stdin（Claude/Codex 注入的 prompt JSON 或纯文本），扫描敏感信息。
 * 命中密钥/token/私钥/生产地址/未脱敏隐私 → exit 2 阻断；否则 exit 0。
 */

import process from 'node:process';
import { recordEvent } from './lib/metrics.mjs';
import { PROMPT_SENSITIVE_PATTERNS, findSensitiveHits } from './lib/sensitive-patterns.mjs';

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

function extractText(raw) {
  try {
    const obj = JSON.parse(raw);
    if (typeof obj === 'string') return obj;
    return obj.prompt || obj.user_prompt || obj.text || obj.input || raw;
  } catch {
    return raw;
  }
}

async function main() {
  const raw = await readStdin();
  const text = extractText(raw);
  const hits = findSensitiveHits(text, PROMPT_SENSITIVE_PATTERNS);

  if (hits.length > 0) {
    for (const h of hits) {
      recordEvent({ hook: 'UserPromptSubmit', level: 'block', rule: '敏感信息', detail: h });
    }
    console.error('\n⛔ AI Hook [UserPromptSubmit] 检测到疑似敏感信息，已阻断：');
    for (const h of hits) console.error(`  - ${h}`);
    console.error('\n请脱敏后重试（替换为占位符、移除真实密钥/token/生产地址）。');
    process.exit(2);
  }

  process.exit(0);
}

main();
