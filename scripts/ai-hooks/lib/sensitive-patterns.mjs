/**
 * sensitive-patterns.mjs — 敏感信息与破坏性变更共享规则库
 *
 * 供 UserPromptSubmit（scan-sensitive.mjs）与 PostToolUse（post-edit-check.mjs）共用。
 */

export const CODE_SENSITIVE_PATTERNS = [
  { name: 'AKIA/AWS Access Key', re: /AKIA[0-9A-Z]{16}/ },
  { name: '疑似 AWS Secret Key', re: /aws.{0,20}?(?:secret|key)[\s:=]{0,3}[A-Z0-9/+=]{40}/i },
  { name: '疑似私钥头', re: /-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----/ },
  { name: '疑似 OpenAI/Anthropic API Key', re: /\bsk-(?:proj-|ant-api\d+-)?[A-Za-z0-9_-]{24,}\b/ },
  { name: '疑似 GitHub Token', re: /\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b/ },
  { name: '疑似硬编码 JWT', re: /eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}/ },
  { name: '疑似硬编码 Bearer Token', re: /['"]bearer\s+[\w.-]{20,}['"]/i },
];

export const PROMPT_SENSITIVE_PATTERNS = [
  ...CODE_SENSITIVE_PATTERNS,
  { name: '疑似 Authorization Bearer Token', re: /bearer\s+[\w.-]{20,}/i },
  { name: '疑似密码赋值', re: /(?:password|passwd|pwd)\s*[:=]\s*['"]?[^\s'"]{6,}/i },
  { name: '疑似生产环境变量写入', re: /\.env\.production/ },
  { name: '疑似真实 AppID（微信 wx 开头 18 位）', re: /wx[0-9a-f]{16}/i },
  { name: '疑似生产域名+凭证组合', re: /(?:prod|production)[^\n]{0,40}(?:password|secret|token|key)/i },
];

export const DESTRUCTIVE_DDL_RE = /\b(?:DROP\s+(?:TABLE|COLUMN|DATABASE|SCHEMA)|TRUNCATE\s+TABLE)\b/i;
export const DESTRUCTIVE_ALLOW_MARKER = /--\s*allow-destructive\b/i;

export function findSensitiveHits(text, patterns = CODE_SENSITIVE_PATTERNS) {
  const hits = [];
  for (const { name, re } of patterns) {
    if (re.test(text)) hits.push(name);
  }
  return hits;
}

export function findDestructiveDdl(content) {
  const lines = content.split(/\r?\n/);
  const hits = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (/^\s*--/.test(line)) continue;
    if (!DESTRUCTIVE_DDL_RE.test(line)) continue;
    const prev = i > 0 ? lines[i - 1] : '';
    if (DESTRUCTIVE_ALLOW_MARKER.test(line) || DESTRUCTIVE_ALLOW_MARKER.test(prev)) continue;
    hits.push({ line: i + 1, text: line.trim().slice(0, 100) });
  }
  return hits;
}
