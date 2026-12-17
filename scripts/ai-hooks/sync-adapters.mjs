#!/usr/bin/env node
/**
 * sync-adapters.mjs — AAIF 一级 Skill 与多工具 Adapter 一致性校验
 *
 * 覆盖范围：
 *   - 单一事实源（母仓 `shared/skills/`，目标仓 `.agents/skills/`）所有一级 `<name>/SKILL.md`
 *   - 核心工作流 Skill 契约校验（按实际已装 profile 自适应校验）
 *   - 已启用非原生工具派生端（Claude / CodeBuddy / Trae / Cursor / Copilot，依 stack-profile.json 的 tools 或已存在目录，亦支持 --require-* 强制）
 *
 * 用法：
 *   node shared/scripts/ai-hooks/sync-adapters.mjs
 *   node scripts/ai-hooks/sync-adapters.mjs --require-claude
 */
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { ADAPTER_REGISTRY } from './lib/adapter-registry.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const IS_TARGET_REPO = existsSync(join(ROOT, '.agents', 'skills'));
const SOURCE_DIR = IS_TARGET_REPO ? join(ROOT, '.agents', 'skills') : join(ROOT, 'skills');

const TOOL_DIRS = Object.fromEntries(
  Object.entries(ADAPTER_REGISTRY)
    .filter(([, cfg]) => typeof cfg.skillsDir === 'function')
    .map(([key, cfg]) => [key, { label: cfg.label, dir: cfg.skillsDir(ROOT), flag: `--require-${key}` }]),
);

const ENTRY_TOOL_FILES = Object.fromEntries(
  Object.entries(ADAPTER_REGISTRY)
    .filter(([, cfg]) => typeof cfg.entryFile === 'function')
    .map(([key, cfg]) => [key, { label: cfg.label, file: cfg.entryFile(ROOT), flag: `--require-${key}` }]),
);

// 母仓强制存在的 10 个正交工作流 + 6 个领域能力 Skill
const MOTHER_REQUIRED_SKILLS = [
  'dev-discover', 'dev-development', 'dev-bugfix', 'dev-refactor',
  'dev-review', 'dev-test', 'dev-gate', 'dev-release', 'dev-task',
  'dev-orchestrate',
  'engineering-craft', 'stability-security', 'testing-qa',
  'design-craft', 'git-delivery', 'memory-governance',
];

// 核心工作流 Skill 必含依赖与红线关键词（按实际安装项校验，兼容 minimal / standard / full）
const CORE_CONTRACTS = {
  'dev-development': {
    mustMention: ['engineering-craft', 'stability-security', 'High Risk', 'conventions.md'],
  },
  'dev-bugfix': {
    mustMention: ['testing-qa', 'stability-security', 'High Risk'],
  },
  'dev-refactor': {
    mustMention: ['engineering-craft', 'testing-qa', 'High Risk'],
  },
  'dev-review': {
    mustMention: ['[CRITICAL]', 'High Risk'],
  },
  'dev-release': {
    mustMention: ['git-delivery', 'testing-qa', 'High Risk'],
  },
};

function readSkill(dir) {
  const p = join(dir, 'SKILL.md');
  return existsSync(p) ? { path: p, content: readFileSync(p, 'utf-8') } : null;
}

function extractFrontmatterName(content) {
  const lines = content.split(/\r?\n/);
  if (lines[0] !== '---') return null;
  for (let i = 1; i < lines.length; i++) {
    if (lines[i] === '---') break;
    const m = lines[i].match(/^name:\s*(\S+)/);
    if (m) return m[1].trim();
  }
  return null;
}

function listSkills(baseDir) {
  if (!existsSync(baseDir)) return [];
  return readdirSync(baseDir, { withFileTypes: true })
    .filter(d => d.isDirectory() && existsSync(join(baseDir, d.name, 'SKILL.md')))
    .map(d => ({ name: d.name, dir: join(baseDir, d.name) }));
}

function loadConfiguredTools() {
  const profilePath = join(ROOT, '.agents', 'stack-profile.json');
  if (!existsSync(profilePath)) return [];
  try {
    const profile = JSON.parse(readFileSync(profilePath, 'utf-8'));
    return Array.isArray(profile.tools) ? profile.tools : [];
  } catch {
    return [];
  }
}

function checkSkillEntry(label, skill, expectedName, sourceContent = null) {
  const issues = [];
  if (!skill) return [`[缺失] ${label} (${expectedName}) 不存在`];

  const name = extractFrontmatterName(skill.content);
  if (name !== expectedName) {
    issues.push(`[${label} name] 期望 "${expectedName}"，实际 "${name}"`);
  }
  if (sourceContent !== null && skill.content !== sourceContent) {
    issues.push(`[${label} 漂移] SKILL.md 内容与单一事实源不一致，请运行 npm run ai:setup-adapters`);
  }
  return issues;
}

function checkCoreContract(label, skill, skillName) {
  const contract = CORE_CONTRACTS[skillName];
  if (!contract || !skill) return [];
  const missing = contract.mustMention.filter(k => !skill.content.includes(k));
  if (missing.length === 0) return [];
  return [`[${label} 核心契约] 缺失必要引用/约束: ${missing.join(', ')}`];
}

function main() {
  const sourceSkills = listSkills(SOURCE_DIR);
  const sourceMap = new Map(sourceSkills.map(s => [s.name, s.dir]));
  const configuredTools = new Set(loadConfiguredTools());

  const sides = [{ label: IS_TARGET_REPO ? '.agents' : 'shared', map: sourceMap, isSource: true }];
  const counts = [`${IS_TARGET_REPO ? '.agents' : 'shared'}: ${sourceSkills.length}`];

  for (const [toolKey, cfg] of Object.entries(TOOL_DIRS)) {
    const list = listSkills(cfg.dir);
    const forced = process.argv.includes(cfg.flag);
    const active = forced || list.length > 0 || (IS_TARGET_REPO && configuredTools.has(toolKey) && existsSync(cfg.dir));
    counts.push(`${cfg.label}: ${list.length}`);
    if (active) {
      sides.push({ label: cfg.label, map: new Map(list.map(s => [s.name, s.dir])), isSource: false });
    }
  }

  const allNames = new Set(sourceMap.keys());
  if (!IS_TARGET_REPO) {
    for (const req of MOTHER_REQUIRED_SKILLS) allNames.add(req);
  }
  for (const s of sides) {
    for (const name of s.map.keys()) allNames.add(name);
  }

  let totalIssues = 0;
  const report = [];

  for (const name of [...allNames].sort()) {
    const issues = [];
    const sourceSkill = sourceMap.has(name) ? readSkill(sourceMap.get(name)) : null;

    for (const s of sides) {
      const entry = s.map.has(name) ? readSkill(s.map.get(name)) : null;
      issues.push(...checkSkillEntry(s.label, entry, name, s.isSource ? null : (sourceSkill?.content ?? null)));
      if (s.isSource) {
        issues.push(...checkCoreContract(s.label, entry, name));
      }
    }

    if (issues.length) {
      totalIssues += issues.length;
      report.push(`\n▶ ${name} (${issues.length} 个问题)`, ...issues.map(i => `  ${i}`));
    } else {
      report.push(`✓ ${name} 一致`);
    }
  }

  for (const [toolKey, cfg] of Object.entries(ENTRY_TOOL_FILES)) {
    const forced = process.argv.includes(cfg.flag);
    const active = forced || (IS_TARGET_REPO && configuredTools.has(toolKey));
    if (!active) continue;
    if (!existsSync(cfg.file)) {
      totalIssues++;
      report.push(`\n▶ ${cfg.label} 薄入口 (1 个问题)`, `  [缺失] ${cfg.file.slice(ROOT.length + 1)} 不存在，请运行 ai:setup-adapters`);
    } else {
      const content = readFileSync(cfg.file, 'utf-8');
      const missingSkills = [...sourceMap.keys()].filter(s => !content.includes(`.agents/skills/${s}/SKILL.md`));
      if (missingSkills.length > 0 && content.includes('GENERATED BY agent-harness')) {
        totalIssues += missingSkills.length;
        report.push(
          `\n▶ ${cfg.label} 薄入口 (${missingSkills.length} 个问题)`,
          ...missingSkills.map(s => `  [漂移] 未索引一级 Skill: ${s}，请运行 ai:setup-adapters`),
        );
      } else {
        report.push(`✓ ${cfg.label} 薄入口一致`);
      }
    }
  }

  console.log('=== Adapter 一致性校验（sync-adapters · AAIF 一级 Skills）===');
  console.log(counts.join('；'));
  console.log(report.join('\n'));

  if (totalIssues > 0) {
    console.log(`\n✗ 发现 ${totalIssues} 处漂移。`);
    process.exit(1);
  }
  console.log('\n✓ 全部 AAIF Skill 与单一事实源一致。');
}

main();
