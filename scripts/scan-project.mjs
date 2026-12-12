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

// 2. 判定 flavor + 技术栈
if (deps['@dcloudio/uni-app'] || has(join(ROOT, 'src/pages.json')) || has(join(ROOT, 'src/manifest.json'))) {
  result.flavor.push('uni-app');
}
if (deps['naive-ui'] || has(join(ROOT, 'src/router/index.ts')) || has(join(ROOT, 'src/router/index.js'))) {
  result.flavor.push('admin-naive');
}

const httpLib = deps.alova ? 'Alova' : deps.axios ? 'axios' : null;
const uiLib = deps['uview-plus'] ? 'uview-plus' : deps['naive-ui'] ? 'naive-ui' : deps['element-plus'] ? 'element-plus' : deps.antd ? 'antd' : null;
const storeLayer = deps['pinia-plugin-persistedstate'] ? 'pinia-plugin-persistedstate'
                 : deps['@dcloudio/uni-app'] ? 'uniStorage(推测)'
                 : deps.pinia ? 'pinia(无持久化)' : null;
const routing = deps['@dcloudio/uni-app'] ? 'pages.json + uni.*' : deps['vue-router'] ? 'vue-router' : null;
const css = deps.unocss ? 'UnoCSS' : deps.sass ? 'SCSS' : null;

result.techStack.httpLib = httpLib;
result.techStack.uiLib = uiLib;
result.techStack.storeLayer = storeLayer;
result.techStack.routing = routing;
result.techStack.css = css;

// 直接映射占位符填值
result.placeholders['<HTTP_LIB>'] = httpLib || '<待确认>';
result.placeholders['<HTTP_LAYER>'] = httpLib === 'Alova' ? 'src/http/alova.ts' : httpLib === 'axios' ? 'src/api/request.ts' : '<待确认>';
result.placeholders['<HTTP_CALLER>'] = httpLib === 'Alova' ? 'http.Get' : httpLib === 'axios' ? 'request.get' : '<待确认>';
result.placeholders['<UI_LIB>'] = uiLib || '<待确认>';
result.placeholders['<UI_LIB_PREFIX>'] = deps['uview-plus'] ? 'up-' : deps['naive-ui'] ? 'N' : '<待确认>';
result.placeholders['<STORE_LAYER>'] = storeLayer || '<待确认>';
result.placeholders['<ROUTING>'] = routing || '<待确认>';
result.placeholders['<PLATFORMS>'] = result.flavor.includes('uni-app') ? 'H5/MP-WEIXIN/APP-PLUS/APP-HARMONY' : '浏览器 SPA';

// 3. 关键文件 → 生成文件清单 + flavor 辅证
const checks = [
  ['src/pages.json', 'pages.json(生成，禁手改)'],
  ['src/manifest.json', 'manifest.json(生成，禁手改)'],
  ['pages.config.ts', 'pages.json 源'],
  ['manifest.config.ts', 'manifest.json 源'],
  ['src/types', 'openapi 生成类型(禁手改)'],
  ['env/.env.project', '项目环境配置(脚本生成)'],
  ['src/Info.plist', 'iOS 配置(生成)'],
  ['src/androidPrivacy.json', 'Android 隐私(生成)'],
  ['uno.config.ts', null],
  ['vite.config.ts', null],
];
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
for (const d of dirs(join(ROOT, 'src/subPackages'))) domains.add(d);     // uni-app 分包
for (const d of dirs(join(ROOT, 'src/views'))) domains.add(d);            // admin 视图
for (const d of dirs(join(ROOT, 'src/pages'))) domains.add(d);            // uni-app 主包页面
const apiDir = join(ROOT, 'src/api');
if (has(apiDir)) {
  for (const f of readdirSync(apiDir)) {
    if (f.endsWith('.ts') || f.endsWith('.js')) domains.add(f.replace(/\.[tj]s$/, ''));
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
