#!/usr/bin/env node
/**
 * scan-sensitive.mjs — UserPromptSubmit Hook
 *
 * 读取 stdin（Claude/Codex 注入的 prompt JSON 或纯文本），扫描敏感信息。
 * 命中密钥/token/私钥/生产地址/未脱敏隐私 → exit 2 阻断；否则 exit 0。
 *
 * 输入：stdin（JSON 或纯文本）
 * 输出：stderr 提示
 * 退出码：0 通过 / 2 阻断
 *
 * 不访问网络、不读文件，仅对 stdin 文本做正则扫描，Windows/PowerShell 兼容。
 */

import process from 'node:process';
import { recordEvent } from './lib/metrics.mjs';

const SENSITIVE_PATTERNS = [
  { name: 'AKIA/AWS Access Key', re: /AKIA[0-9A-Z]{16}/ },
  { name: '疑似 AWS Secret Key', re: /aws.{0,20}?(?:secret|key)[\s:=]{0,3}[A-Z0-9/+=]{40}/i },
  { name: '疑似私钥头', re: /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/ },
  { name: '疑似 JWT', re: /eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}/ },
  { name: '疑似Authorization Bearer Token', re: /bearer\s+[\w.-]{20,}/i },
  { name: '疑似密码赋值', re: /(?:password|passwd|pwd)\s*[:=]\s*['"]?[^\s'"]{6,}/i },
  { name: '疑似生产环境变量写入', re: /\.env\.production/ },
  { name: '疑似真实 AppID（微信 wx 开头 18 位）', re: /wx[0-9a-f]{16}/i },
  { name: '疑似生产域名+凭证组合', re: /(?:prod|production)[^\n]{0,40}(?:password|secret|token|key)/i },
];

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
    // 兜底：若 3s 无输入，按空处理
    setTimeout(() => resolve(data), 3000);
  });
}

function extractText(raw) {
  // Claude/Codex 通常注入 JSON，尝试取常见字段；失败则用原文
  try {
    const obj = JSON.parse(raw);
    if (typeof obj === 'string')
return obj;
    return obj.prompt || obj.user_prompt || obj.text || obj.input || raw;
  }
 catch {
    return raw;
  }
}

async function main() {
  const raw = await readStdin();
  const text = extractText(raw);

  const hits = [];
  for (const { name, re } of SENSITIVE_PATTERNS) {
    if (re.test(text))
hits.push(name);
  }

  if (hits.length > 0) {
    // 度量记录（T10）：只记规则名，不记命中的明文（防泄露）
    for (const h of hits) {
      recordEvent({ hook: 'UserPromptSubmit', level: 'block', rule: '敏感信息', detail: h });
    }
    console.error('\n⛔ AI Hook [UserPromptSubmit] 检测到疑似敏感信息，已阻断：');
    for (const h of hits) console.error(`  - ${h}`);
    console.error('\n请脱敏后重试（替换为占位符、移除真实密钥/token/生产地址）。');
    console.error('如确为误报，可由人工执行该操作，不让 AI 绕过。');
    process.exit(2);
  }

  process.exit(0);
}

main();
