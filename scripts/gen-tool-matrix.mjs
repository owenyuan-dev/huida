#!/usr/bin/env node
/**
 * gen-tool-matrix.mjs — 由 ADAPTER_REGISTRY 生成工具能力矩阵
 *
 * 用法：
 *   node shared/scripts/gen-tool-matrix.mjs          # 写入 docs/TOOL-MATRIX*.md
 *   node shared/scripts/gen-tool-matrix.mjs --check  # 只校验，漂移则 exit 1
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { ADAPTER_REGISTRY } from './ai-hooks/lib/adapter-registry.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..', '..');
const CHECK = process.argv.includes('--check');
const START = '<!-- TOOL_MATRIX_START -->';
const END = '<!-- TOOL_MATRIX_END -->';

const TARGETS = [
  {
    file: 'docs/TOOL-MATRIX.md',
    headers: ['工具', '规则入口', 'Skills 落点', 'Subagents', '适配模式'],
    native: '原生读取 `AGENTS.md`',
    source: '以 `AGENTS.md` 为源（未生成入口）',
    nativeAgents: '使用 Codex 自身机制',
    none: '无文件级 subagent',
  },
  {
    file: 'docs/TOOL-MATRIX.en.md',
    headers: ['Tool', 'Rules entry', 'Skills location', 'Subagents', 'Mode'],
    native: 'reads `AGENTS.md` natively',
    source: 'uses `AGENTS.md` as source (no entry generated)',
    nativeAgents: 'Codex-native mechanism',
    none: 'no file-based subagents',
  },
];

function rel(fn) {
  return fn('').replace(/\\/g, '/').replace(/^\/+/, '');
}

function fmt(value) {
  return value.startsWith('.') ? `\`${value}\`` : value;
}

function renderTable(target) {
  const [tool, rules, skills, agents, mode] = target.headers;
  const lines = [
    `| ${tool} | ${rules} | ${skills} | ${agents} | ${mode} |`,
    '| :--- | :--- | :--- | :--- | :--- |',
  ];
  for (const cfg of Object.values(ADAPTER_REGISTRY)) {
    const rulesEntry = typeof cfg.entryFile === 'function'
      ? rel(cfg.entryFile)
      : cfg.rulesKind === 'source' ? target.source : target.native;
    const skillsDir = typeof cfg.skillsDir === 'function'
      ? `${rel(cfg.skillsDir)}/<name>/SKILL.md`
      : cfg.mode === 'native' ? '.agents/skills/<name>/SKILL.md' : '—';
    const agentsDir = typeof cfg.agentsDir === 'function'
      ? `${rel(cfg.agentsDir)}/*.md`
      : cfg.agentsKind === 'native' ? target.nativeAgents : target.none;
    const mode = [cfg.entryFile ? 'entry' : null, (cfg.skillsDir || cfg.agentsDir) ? 'mirror' : null]
      .filter(Boolean)
      .join(' + ') || cfg.mode;
    lines.push(`| ${cfg.label} | ${fmt(rulesEntry)} | ${fmt(skillsDir)} | ${fmt(agentsDir)} | ${mode} |`);
  }
  return lines.join('\n');
}

let failed = false;
for (const target of TARGETS) {
  const file = path.join(ROOT, target.file);
  const content = fs.readFileSync(file, 'utf-8').replace(/\r\n/g, '\n');
  const start = content.indexOf(START);
  const end = content.indexOf(END);
  if (start === -1 || end === -1 || end < start) {
    console.error(`✗ ${target.file} 缺少 ${START} / ${END} 标记`);
    process.exit(1);
  }
  const next = `${content.slice(0, start + START.length)}\n${renderTable(target)}\n${content.slice(end)}`;
  if (next === content) {
    console.log(`✓ ${target.file} 已是最新`);
    continue;
  }
  if (CHECK) {
    console.error(`✗ ${target.file} 与 ADAPTER_REGISTRY 不一致，请运行 node shared/scripts/gen-tool-matrix.mjs`);
    failed = true;
    continue;
  }
  fs.writeFileSync(file, next, 'utf-8');
  console.log(`✓ 已更新 ${target.file}`);
}

if (failed) process.exit(1);
