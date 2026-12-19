#!/usr/bin/env node
/**
 * setup-adapters.mjs — 从 .agents 单一源按需派生多工具入口（ADAPTER_REGISTRY 架构）
 *
 * 工具选择优先级：CLI `--tools=claude,codex,cursor,copilot,codebuddy,trae` > `.agents/stack-profile.json` 的 `tools` > 默认 `['claude']`。
 * - `claude` / `codebuddy` / `trae`：将 `.agents/skills/<name>/SKILL.md` 与 `.agents/agents/*.md` 增量同步到对应工具目录（自动清理已移除的旧技能）。
 * - `codex`：原生直接读取根 `AGENTS.md` + `.agents/skills/`，无需复制副本。
 * - `cursor`：生成薄路由入口 `.cursor/rules/ai-harness.mdc`（`alwaysApply: true`），并镜像 `.cursor/skills/` 与 `.cursor/agents/`。
 * - `copilot`：生成薄路由入口 `.github/copilot-instructions.md`（带托管标记，绝不覆盖手写文件），并镜像 `.github/skills/` 与 `.github/agents/`。
 * - `memory` 镜像默认 opt-in，需显式传入 `--sync-memory`。
 */
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { homedir } from 'node:os';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { ADAPTER_REGISTRY, LEGACY_MARKERS, MANAGED_MARKER, buildCopilotEntry, buildCursorEntry } from './lib/adapter-registry.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const SOURCE_DIR = existsSync(join(ROOT, '.agents', 'skills'))
  ? join(ROOT, '.agents', 'skills')
  : join(ROOT, 'skills');
const MEMORY_SOURCE_DIR = existsSync(join(ROOT, '.agents', 'memory'))
  ? join(ROOT, '.agents', 'memory')
  : join(ROOT, 'memory');
const AGENTS_SOURCE_DIR = existsSync(join(ROOT, '.agents', 'agents'))
  ? join(ROOT, '.agents', 'agents')
  : join(ROOT, 'agents');

const SYNC_MEMORY = process.argv.includes('--sync-memory');
const TOOLS_ARG = process.argv.find(a => a.startsWith('--tools='))?.slice('--tools='.length);

function resolveTools() {
  if (TOOLS_ARG) {
    const requested = TOOLS_ARG.split(',').map(s => s.trim()).filter(Boolean);
    const invalid = requested.filter(t => !(t in ADAPTER_REGISTRY));
    if (invalid.length) {
      throw new Error(`未知工具: ${invalid.join(', ')}（支持: ${Object.keys(ADAPTER_REGISTRY).join(', ')}）`);
    }
    return requested;
  }
  const profilePath = join(ROOT, '.agents', 'stack-profile.json');
  if (existsSync(profilePath)) {
    try {
      const profile = JSON.parse(readFileSync(profilePath, 'utf-8'));
      if (Array.isArray(profile.tools) && profile.tools.length > 0) {
        return profile.tools.filter(t => t in ADAPTER_REGISTRY);
      }
    } catch { /* ignore invalid json */ }
  }
  return ['claude'];
}

async function safeRm(target, maxRetries = 3, delayMs = 200) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      rmSync(target, { recursive: true, force: true });
      return;
    } catch (err) {
      if (i < maxRetries - 1 && err.code === 'ENOTEMPTY') {
        await new Promise(r => setTimeout(r, delayMs * (i + 1)));
        continue;
      }
      throw err;
    }
  }
}

function deriveClaudeMemoryDir(root) {
  const hash = root.replace(/[^A-Za-z0-9]/g, '-');
  return join(homedir(), '.claude', 'projects', hash, 'memory');
}

function syncMemoryToClaude() {
  if (!existsSync(MEMORY_SOURCE_DIR)) return;
  const claudeMemoryDir = deriveClaudeMemoryDir(ROOT);

  if (existsSync(claudeMemoryDir)) {
    for (const file of readdirSync(claudeMemoryDir)) {
      if (!file.endsWith('.md')) continue;
      const srcFile = join(MEMORY_SOURCE_DIR, file);
      if (!existsSync(srcFile)) {
        cpSync(join(claudeMemoryDir, file), srcFile);
        console.log(`  回流镜像独有 memory: ${file}`);
      }
    }
  }

  try {
    mkdirSync(claudeMemoryDir, { recursive: true });
    rmSync(claudeMemoryDir, { recursive: true, force: true });
    cpSync(MEMORY_SOURCE_DIR, claudeMemoryDir, { recursive: true });
    const count = readdirSync(MEMORY_SOURCE_DIR).filter(f => f.endsWith('.md')).length;
    console.log(`Memory 镜像: ${count} 个 .md → ${claudeMemoryDir.replace(homedir(), '~')}`);
  } catch (err) {
    console.warn(`Memory 镜像同步跳过: ${err.message}`);
  }
}

function listSourceSkills() {
  if (!existsSync(SOURCE_DIR)) {
    throw new Error(`source skills dir not found: ${SOURCE_DIR}`);
  }
  return readdirSync(SOURCE_DIR, { withFileTypes: true })
    .filter(e => e.isDirectory() && existsSync(join(SOURCE_DIR, e.name, 'SKILL.md')))
    .map(e => e.name)
    .sort();
}

function syncAgents(tools) {
  if (!existsSync(AGENTS_SOURCE_DIR)) return;
  const sourceFiles = readdirSync(AGENTS_SOURCE_DIR, { withFileTypes: true })
    .filter(e => e.isFile() && e.name.endsWith('.md'))
    .map(e => e.name);
  if (sourceFiles.length === 0) return;

  const sourceSet = new Set(sourceFiles);
  for (const toolKey of tools) {
    const cfg = ADAPTER_REGISTRY[toolKey];
    if (!cfg.agentsDir) continue;
    const dir = cfg.agentsDir(ROOT);
    mkdirSync(dir, { recursive: true });
    for (const file of readdirSync(dir)) {
      if (file.endsWith('.md') && !sourceSet.has(file)) {
        rmSync(join(dir, file), { force: true });
      }
    }
    for (const file of sourceFiles) {
      cpSync(join(AGENTS_SOURCE_DIR, file), join(dir, file));
    }
    console.log(`Agents 镜像(${cfg.label}): ${sourceFiles.length} 个`);
  }
}

function syncEntryAdapter(cfg, skills) {
  const target = cfg.entryFile(ROOT);
  const rendered = cfg.render(skills);
  if (existsSync(target)) {
    const prev = readFileSync(target, 'utf-8');
    if (!prev.includes(MANAGED_MARKER) && !LEGACY_MARKERS.some(marker => prev.includes(marker))) {
      console.warn(`⚠ ${cfg.label} 入口已存在且为手写文件，跳过覆盖: ${target}`);
      return;
    }
  }
  mkdirSync(dirname(target), { recursive: true });
  writeFileSync(target, rendered, 'utf-8');
  console.log(`薄入口(${cfg.label}): 写入 ${target.slice(ROOT.length + 1)}（索引 ${skills.length} 个一级 Skill）`);
}

async function main() {
  const tools = resolveTools();
  const skills = listSourceSkills();
  if (skills.length === 0) {
    throw new Error('no AAIF skills (<name>/SKILL.md) found under .agents/skills');
  }
  const skillSet = new Set(skills);

  for (const toolKey of tools) {
    const cfg = ADAPTER_REGISTRY[toolKey];
    if (cfg.mode === 'native') {
      console.log(`Skills(${cfg.label}): 原生读取 .agents/skills/（免复制）`);
      continue;
    }
    if (cfg.entryFile) syncEntryAdapter(cfg, skills);
    if (!cfg.skillsDir) continue;
    const dir = cfg.skillsDir(ROOT);
    mkdirSync(dir, { recursive: true });
    for (const existing of readdirSync(dir, { withFileTypes: true })) {
      if (existing.isDirectory() && !skillSet.has(existing.name)) {
        await safeRm(join(dir, existing.name));
      }
    }
    for (const skill of skills) {
      const source = join(SOURCE_DIR, skill);
      const target = join(dir, skill);
      await safeRm(target);
      cpSync(source, target, { recursive: true });
    }
    console.log(`Skills 镜像(${cfg.label}): ${skills.length} 个一级 Skill`);
  }

  console.log(`=== Adapter 生成完成（tools: ${tools.join(', ')}，共 ${skills.length} 个 AAIF Skill）===`);
  syncAgents(tools);

  if (SYNC_MEMORY && tools.includes('claude')) {
    syncMemoryToClaude();
  } else if (SYNC_MEMORY) {
    console.log('Memory 镜像跳过：未启用 claude 工具');
  } else {
    console.log('Memory 未镜像（默认 opt-in；需要时加 --sync-memory）');
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  main().catch(err => {
    console.error(err.message || err);
    process.exit(1);
  });
}
