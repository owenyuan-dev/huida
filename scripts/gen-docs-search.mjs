#!/usr/bin/env node
/**
 * gen-docs-search.mjs — 生成 docs/search-index.json
 *
 * 扫描根目录与 docs/ 下的 Markdown，按二级标题切分，供静态搜索页使用。
 *
 * 用法：
 *   node shared/scripts/gen-docs-search.mjs
 *   node shared/scripts/gen-docs-search.mjs --check
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'docs', 'search-index.json');
const CHECK = process.argv.includes('--check');
const BASE = 'https://github.com/owenyuan-dev/agent-harness/blob/main/';

function categoryFor(file) {
  if (file === 'docs/docs.html' || file === 'docs/catalog.html') return 'site';
  if (/^(README|QUICKSTART)(\.en)?\.md$/.test(file)) return 'start';
  if (/^(CONTRIBUTING|CODE_OF_CONDUCT|SECURITY|CHANGELOG)\.md$/.test(file)) return 'community';
  if (/^docs\/(GOOD-FIRST-ISSUES|CHECKLIST|EXTENDING|EXTERNAL-SKILLS|MIGRATION-2026|ROADMAP-2027Q1)\.(en\.)?md$/.test(file)) return 'operations';
  if (file === 'TEAM_USAGE.md') return 'operations';
  if (/^docs\/(ARCHITECTURE|PLAYBOOK|TOOL-MATRIX|CATALOG)/.test(file)) return 'concepts';
  return 'other';
}

function listMarkdown() {
  const files = fs.readdirSync(ROOT)
    .filter(f => f.endsWith('.md'))
    .map(f => f);
  const docs = fs.readdirSync(path.join(ROOT, 'docs'))
    .filter(f => f.endsWith('.md'))
    .map(f => `docs/${f}`);
  return [...files, ...docs].sort();
}

function slug(title) {
  return title.toLowerCase()
    .replace(/[`*_~[\](){}:：，。！？、；;,.!?'"“”‘’/\\|<>]/g, '')
    .replace(/\s+/g, '-');
}

function plain(md) {
  return md
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[*_>#|-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function entriesFor(file, content) {
  const lines = content.replace(/\r\n/g, '\n').split('\n');
  let title = path.basename(file, '.md');
  const sections = [];
  let current = { section: 'Overview', anchor: '', body: [] };
  for (const line of lines) {
    const h1 = line.match(/^#\s+(.+)/);
    if (h1 && title === path.basename(file, '.md')) {
      title = h1[1].trim();
      continue;
    }
    const h2 = line.match(/^##\s+(.+)/);
    if (h2) {
      if (current.body.some(Boolean)) sections.push(current);
      current = { section: h2[1].trim(), anchor: slug(h2[1].trim()), body: [] };
      continue;
    }
    current.body.push(line);
  }
  if (current.body.some(Boolean)) sections.push(current);

  return sections.map(s => ({
    title,
    section: s.section,
    path: file,
    category: categoryFor(file),
    anchor: s.anchor,
    url: `${BASE}${file}${s.anchor ? `#${s.anchor}` : ''}`,
    text: plain(s.body.join('\n')).slice(0, 1200),
  })).filter(e => e.text || e.section !== 'Overview');
}

const entries = [];
for (const file of listMarkdown()) {
  const content = fs.readFileSync(path.join(ROOT, file), 'utf-8');
  entries.push(...entriesFor(file, content));
}
entries.push({
  title: 'Documentation hub',
  section: 'Navigation',
  path: 'docs/docs.html',
  category: 'site',
  anchor: '',
  url: './docs.html',
  text: 'quickstart architecture tool matrix playbook catalog operations community',
});
entries.push({
  title: 'Skill Catalog',
  section: 'Search',
  path: 'docs/catalog.html',
  category: 'site',
  anchor: '',
  url: './catalog.html',
  text: 'search all skills by name description flavor container',
});
entries.push({
  title: 'Agent Harness 首页',
  section: '站点导航',
  path: 'docs/index.zh-CN.html',
  category: 'site',
  anchor: '',
  url: './index.zh-CN.html',
  text: '多技术栈 AI 工程底座 quickstart 快速开始 工具 文档',
});
entries.push({
  title: '文档导航（中文）',
  section: '站点导航',
  path: 'docs/docs.zh-CN.html',
  category: 'site',
  anchor: '',
  url: './docs.zh-CN.html',
  text: '快速开始 核心概念 运维 扩展 社区',
});
entries.push({
  title: 'Skill 目录（中文）',
  section: '搜索',
  path: 'docs/catalog.zh-CN.html',
  category: 'site',
  anchor: '',
  url: './catalog.zh-CN.html',
  text: '按名称 描述 Flavor 搜索全部 Skills',
});
entries.push({
  title: '搜索（中文）',
  section: '搜索',
  path: 'docs/search.zh-CN.html',
  category: 'site',
  anchor: '',
  url: './search.zh-CN.html',
  text: '搜索文档标题与正文 分类 排序',
});
entries.push({
  title: 'Agent Harness is now public',
  section: 'Launch',
  path: 'docs/blog.html',
  category: 'site',
  anchor: '',
  url: './blog.html',
  text: 'launch v0.12.0 AI coding agent harness AGENTS.md agent skills hard gates',
});
entries.push({
  title: 'Agent Harness 正式发布',
  section: '发布',
  path: 'docs/blog.zh-CN.html',
  category: 'site',
  anchor: '',
  url: './blog.zh-CN.html',
  text: '发布 v0.12.0 AI 编程助手 Harness AGENTS.md Agent Skills 硬门禁',
});

const rendered = JSON.stringify(entries, null, 2) + '\n';
const current = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf-8').replace(/\r\n/g, '\n') : '';

if (CHECK) {
  if (current === rendered) {
    console.log('✓ docs/search-index.json 已是最新');
    process.exit(0);
  }
  console.error('✗ docs/search-index.json 已漂移，请运行 node shared/scripts/gen-docs-search.mjs');
  process.exit(1);
}

fs.writeFileSync(OUT, rendered, 'utf-8');
console.log(`✓ 已写入 docs/search-index.json（${entries.length} 条）`);
