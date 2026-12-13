#!/usr/bin/env node
/**
 * scan-project.mjs — 项目技术栈/目录/业务自动分析（接入辅助）
 *
 * 供 project-bootstrap-sskill 的 AI 消费：输出 JSON，AI 基此生成 .agents/project/* + 填占位符。
 * 纯 Node 内置，零依赖。
 *
 * 用法：node scripts/scan-project.mjs [项目根路径]    # 默认 cwd
 */
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import process from 'node:process';
import { loadFlavorCatalog } from './ai-hooks/lib/stack-patterns.mjs';

const ROOT = process.argv[2] || process.cwd();
const has = (p) => existsSync(p);
const dirs = (p) => has(p) ? readdirSync(p).filter(n => { try { return statSync(join(p, n)).isDirectory(); } catch { return false; } }) : [];

const result = {
  root: ROOT,
  flavor: [],
  techStack: {},
  dirStructure: {},
  businessDomains: [],
  genFiles: [],
  placeholders: {},   // 直接给占位符填值用
  hints: [],
};

// 1. package.json：依赖 + scripts
const pkgPath = join(ROOT, 'package.json');
let deps = {};
if (has(pkgPath)) {
  try {
    const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'));
    deps = { ...pkg.dependencies, ...pkg.devDependencies };
    result.techStack.allDeps = Object.keys(deps);
    result.scripts = pkg.scripts || {};
  } catch { result.hints.push('package.json 解析失败'); }
}

// 2. 判定 flavor + 技术栈（识别签名来自 .agents/presets/flavor-patterns.json）
const catalog = loadFlavorCatalog(ROOT);

function matchSignature(signatures) {
  for (const [label, keys] of Object.entries(signatures || {})) {
    if (keys.some(k => deps[k])) return label;
  }
  return null;
}

for (const [name, cfg] of Object.entries(catalog.flavors || {})) {
  const sig = cfg.detect || {};
  const depHit = (sig.deps || []).some(d => deps[d]);
  const fileHit = (sig.files || []).some(f => has(join(ROOT, f)));
  if (depHit || fileHit) result.flavor.push(name);
}

const httpLib = matchSignature(catalog.httpLibSignatures);
const uiLib = matchSignature(catalog.uiLibSignatures);
const storeLayer = matchSignature(catalog.storeLayerSignatures);
const routing = matchSignature(catalog.routingSignatures);
const css = matchSignature(catalog.cssSignatures);

result.techStack.httpLib = httpLib;
result.techStack.uiLib = uiLib;
result.techStack.storeLayer = storeLayer;
result.techStack.routing = routing;
result.techStack.css = css;

// 直接映射占位符填值
result.placeholders['<HTTP_LIB>'] = httpLib || '<待确认>';
result.placeholders['<HTTP_LAYER>'] = catalog.httpLayerPaths?.[httpLib] || '<待确认>';
result.placeholders['<HTTP_CALLER>'] = catalog.httpCallerPatterns?.[httpLib] || '<待确认>';
result.placeholders['<UI_LIB>'] = uiLib || '<待确认>';
result.placeholders['<UI_LIB_PREFIX>'] = catalog.uiLibPrefixes?.[uiLib] || '<待确认>';
result.placeholders['<STORE_LAYER>'] = storeLayer || '<待确认>';
result.placeholders['<ROUTING>'] = routing || '<待确认>';
result.placeholders['<PLATFORMS>'] = result.flavor.map(f => catalog.platformsByFlavor?.[f]).filter(Boolean).join(' / ') || '浏览器 SPA';

// 3. 关键文件 → 生成文件清单 + flavor 辅证
const checks = catalog.generatedFileChecks || [];
for (const [rel, gen] of checks) {
  if (has(join(ROOT, rel)) && gen) result.genFiles.push(gen);
}
result.placeholders['<GEN_FILES>'] = result.genFiles.join(' / ') || 'src/types/';

// 4. src/ 目录结构
const srcDir = join(ROOT, 'src');
if (has(srcDir)) {
  result.dirStructure.srcTop = dirs(srcDir);
}

// 5. 业务模块推断
const domains = new Set();
for (const rel of (catalog.domainDirs || [])) {
  const abs = join(ROOT, rel);
  for (const d of dirs(abs)) domains.add(d);
  if (has(abs)) {
    for (const f of readdirSync(abs)) {
      if (f.endsWith('.ts') || f.endsWith('.js')) domains.add(f.replace(/\.[tj]s$/, ''));
    }
  }
}
result.businessDomains = [...domains];
result.placeholders['<BUSINESS_DOMAINS>'] = result.businessDomains.slice(0, 10).join(' / ') || '<待填>';

// 6. hints
if (!result.flavor.length) result.hints.push('未识别 flavor（缺 @dcloudio/uni-app / naive-ui / pages.json / router），请人工确认');
if (!httpLib) result.hints.push('未识别请求库（package.json 无 alova/axios），请人工确认 <HTTP_LIB>');
if (!uiLib) result.hints.push('未识别 UI 库，请人工确认 <UI_LIB>');
if (!result.businessDomains.length) result.hints.push('未提取到业务模块（src/views | subPackages | pages | api 为空），请人工填 <BUSINESS_DOMAINS>');

console.log(JSON.stringify(result, null, 2));
