#!/usr/bin/env node
/**
 * 隐私文档产物检测脚本
 *
 * 检测 privacy-doc-skill 生成的 md/html 产物的合规性：
 * 1. 占位符残留（{{xxx}} 未替换 → 合规风险，文档出现字面占位）
 * 2. 法务字段占位标记残留（【待填】/XXXXXXXX 等，提示人工补全未完成）
 * 3. URL 格式合法性（协议链接须 http/https + 合法域名）
 *
 * 静态校验，**不发网络请求**（避免内网域名不可达误报、CI 不稳定、未上传链接误报）。
 * URL 与 agreement 配置的一致性由 privacy-doc-skill 生成时保证（从 config 读 URL 替换）。
 *
 * 用法:
 *   node scripts/check-privacy-docs.mjs                  # 默认 --all，扫 local/privacy-docs/{project}/
 *   node scripts/check-privacy-docs.mjs qianyueji        # 只扫指定项目
 *   node scripts/check-privacy-docs.mjs --all --dir ./custom/path
 *
 * 产物目录约定：local/privacy-docs/{project}/{privacy-policy|user-agreement}.{md,html}
 * （local/ 已 gitignore，对齐 dev-delivery-lifecycle 约定）
 *
 * ⚠️ High Risk：隐私文档是合规链路，占位残留/法务字段缺失属合规风险，发现须修复后再上线。
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import * as process from 'node:process';

// ========================================
// 参数解析（对齐 generate-android-privacy.ts 风格）
// ========================================
const args = process.argv.slice(2);
const allMode = args.includes('--all') || args.length === 0 || (args.length === 2 && args.includes('--dir'));
const dirIdx = args.indexOf('--dir');
const customDir = dirIdx !== -1 ? args[dirIdx + 1] : null;
// 过滤项目名：跳过 flag（--xxx）及 --dir 的值（避免 './xxx' 被误当项目名）
const projects = [];
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--dir') { i++; continue; } // 跳过 --dir 及其值
  if (args[i].startsWith('-')) continue;       // 跳过其他 flag
  if (args[i] === 'all') continue;
  projects.push(args[i]);
}

const OUTPUT_BASE = customDir
  ? path.resolve(customDir)
  : path.resolve(process.cwd(), 'local/privacy-docs');

console.log(`[check-privacy-docs] 扫描根目录: ${OUTPUT_BASE}`);
console.log(`[check-privacy-docs] 模式: ${allMode ? '全部项目' : projects.join(', ')}`);

// ========================================
// 检测规则
// ========================================
// 占位符残留：{{xxx}} 形式（隐私文档模板占位符规范见 placeholder-spec.md）
const PLACEHOLDER_RE = /\{\{\s*([a-zA-Z]+)\s*\}\}/g;

// 法务字段占位标记残留（privacy-doc-skill 降级时留的待填标记）
// 待填[\s：:] 匹配「待填+空白/冒号」（覆盖"待填 ICP备案号"、"待填：xxx"等多种降级写法）
const LEGAL_TODO_RE = /【待填[^】]*】|XXXXXXXX|待填[\s：:]|【需法务/g;

// URL 格式校验：提取 href/src 中的 URL，校验 http/https + 合法域名
const URL_RE = /(?:href|src)\s*=\s*["']([^"']+)["']/g;
const VALID_URL_RE = /^https?:\/\/[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+([/?#].*)?$/;

// 扫描的文档类型（双清单已于 2026-08-13 并入隐私政策附录，不再独立产物；
// collected-info-list / third-party-sharing-list 现作为隐私政策附录A/B 存在，由 privacy-policy 校验覆盖）
const DOC_FILES = [
  'privacy-policy.md',
  'privacy-policy.html',
  'user-agreement.md',
  'user-agreement.html',
];

// ========================================
// 单文件检测
// ========================================
/**
 * @param {string} file 文件绝对路径
 * @returns {{ errors: string[], warnings: string[] }}
 */
function scanFile(file) {
  const errors = [];
  const warnings = [];

  if (!fs.existsSync(file)) {
    return { errors, warnings, skipped: true };
  }

  const content = fs.readFileSync(file, 'utf-8');
  const lines = content.split(/\r?\n/);
  const relName = path.basename(file);

  // 1. 占位符残留（错误级）—— 跳过 <!-- --> 注释块内的 {{xxx}}（注释里的占位符说明非真残留）
  let inComment = false;
  lines.forEach((line, i) => {
    let workLine = line;
    if (inComment) {
      const endIdx = line.indexOf('-->');
      if (endIdx !== -1) { inComment = false; workLine = line.slice(endIdx + 3); }
      else { return; } // 整行在注释块内，跳过
    }
    const startIdx = workLine.indexOf('<!--');
    if (startIdx !== -1) {
      const endIdx = workLine.indexOf('-->', startIdx);
      if (endIdx !== -1) {
        workLine = workLine.slice(0, startIdx) + workLine.slice(endIdx + 3);
      } else {
        workLine = workLine.slice(0, startIdx);
        inComment = true;
      }
    }
    PLACEHOLDER_RE.lastIndex = 0;
    let match;
    while ((match = PLACEHOLDER_RE.exec(workLine)) !== null) {
      errors.push(`${relName}:${i + 1} 占位符未替换 {{${match[1]}}}`);
    }
  });

  // 2. 法务字段占位标记残留（警告级）
  lines.forEach((line, i) => {
    if (LEGAL_TODO_RE.test(line)) {
      LEGAL_TODO_RE.lastIndex = 0;
      const m = line.match(LEGAL_TODO_RE);
      warnings.push(`${relName}:${i + 1} 法务字段待补全: ${m ? m[0] : ''}`);
    }
  });

  // 3. URL 格式校验（仅 .html，md 无 href）
  if (file.endsWith('.html')) {
    URL_RE.lastIndex = 0;
    let match;
    const checked = new Set();
    while ((match = URL_RE.exec(content)) !== null) {
      const url = match[1];
      if (checked.has(url)) continue;
      checked.add(url);
      // 跳过锚点、协议相对、非 http(s)（如 tel:/mailto:）
      if (url.startsWith('#') || url.startsWith('//') || /^(tel|mailto):/i.test(url)) continue;
      if (!VALID_URL_RE.test(url)) {
        errors.push(`${relName} URL 格式非法: ${url}`);
      }
    }
  }

  return { errors, warnings, skipped: false };
}

// ========================================
// 单项目检测
// ========================================
function scanProject(project) {
  const projectDir = path.resolve(OUTPUT_BASE, project);
  if (!fs.existsSync(projectDir)) {
    console.warn(`[check-privacy-docs] 项目 ${project} 无产物目录（${projectDir}），跳过。若需生成请先运行 privacy-doc-skill。`);
    return { project, fileCount: 0, errors: 0, warnings: 0 };
  }

  console.log(`\n[${project}]`);
  let fileCount = 0;
  let totalErrors = 0;
  let totalWarnings = 0;

  for (const doc of DOC_FILES) {
    const file = path.resolve(projectDir, doc);
    const { errors, warnings, skipped } = scanFile(file);
    if (skipped) {
      console.log(`  ⊙ ${doc}（不存在，跳过）`);
      continue;
    }
    fileCount++;
    if (errors.length === 0 && warnings.length === 0) {
      console.log(`  ✅ ${doc}`);
    }
    for (const e of errors) console.log(`  ❌ ${e}`);
    for (const w of warnings) console.log(`  ⚠️  ${w}`);
    totalErrors += errors.length;
    totalWarnings += warnings.length;
  }

  console.log(`  小计: ${fileCount} 文件, ${totalErrors} 错误, ${totalWarnings} 警告`);
  return { project, fileCount, errors: totalErrors, warnings: totalWarnings };
}

// ========================================
// 主流程
// ========================================
function main() {
  if (!fs.existsSync(OUTPUT_BASE)) {
    console.warn(`[check-privacy-docs] 产物根目录不存在: ${OUTPUT_BASE}`);
    console.warn(`[check-privacy-docs] 请先运行 privacy-doc-skill 生成隐私文档后再检测。`);
    process.exit(0);
  }

  // 扫描全部项目：列举 OUTPUT_BASE 下的一级目录
  const targetProjects = allMode
    ? fs.readdirSync(OUTPUT_BASE, { withFileTypes: true })
        .filter(d => d.isDirectory())
        .map(d => d.name)
    : projects;

  if (targetProjects.length === 0) {
    console.warn(`[check-privacy-docs] 未找到待检测项目目录。`);
    process.exit(0);
  }

  let totalErrors = 0;
  let totalWarnings = 0;
  const results = [];
  for (const p of targetProjects) {
    const r = scanProject(p);
    results.push(r);
    totalErrors += r.errors;
    totalWarnings += r.warnings;
  }

  console.log(`\n[check-privacy-docs] 总计: ${results.reduce((s, r) => s + r.fileCount, 0)} 文件, ${totalErrors} 错误, ${totalWarnings} 警告`);

  if (totalErrors > 0) {
    console.error(`[check-privacy-docs] ❌ 检测未通过（${totalErrors} 个错误），请修复占位残留/URL 问题后再上线。`);
    process.exit(1);
  }
  else {
    console.log(`[check-privacy-docs] ✅ 检测通过${totalWarnings > 0 ? `（${totalWarnings} 个法务字段待补全警告，上线前须人工核实）` : ''}。`);
    process.exit(0);
  }
}

main();
