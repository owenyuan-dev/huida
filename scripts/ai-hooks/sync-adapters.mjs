#!/usr/bin/env node
/**
 * sync-adapters.mjs — 多技术栈通用 dev-* Adapter 一致性校验
 */
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const CLAUDE_DIR = join(ROOT, '.claude', 'skills');
const CODEBUDDY_DIR = join(ROOT, '.codebuddy', 'skills');
const CODEX_DIR = existsSync(join(ROOT, '.agents', 'skills'))
  ? join(ROOT, '.agents', 'skills')
  : join(ROOT, 'skills');

const REQUIRE_CLAUDE = process.argv.includes('--require-claude');
const REQUIRE_CODEBUDDY = process.argv.includes('--require-codebuddy');

// 跨技术栈中性的必读核心 Skill 映射（具体语言栈由各项目的 flavor 按需挂载）
const SKILL_MAP = {
  'development': ['workflow-orchestration-skill', 'api-skill'],
  'bugfix': ['review-skill', 'testing-skill'],
  'refactor': ['workflow-orchestration-skill', 'review-skill', 'testing-skill'],
  'pr-review': ['review-skill', 'testing-skill'],
  'release': ['release-skill', 'testing-skill', 'git-mr-skill', 'env-debug-skill', 'pre-release-review-skill', 'git-release-merge-skill'],
};

const REQUIRED_KEYWORDS = ['generated-files-rules.md', 'High Risk'];
const NON_CODING_WORKFLOWS = new Set(['pr-review']);
const NON_CODING_KEYWORDS = ['High Risk'];

function readAdapter(dir) {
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

function extractWorkflowRef(content) {
  const m = content.match(/\.agents\/workflows\/([\w-]+)\.md/);
  return m ? m[1] : null;
}

function extractMustReadSkills(content) {
  const m = content.match(/必读\s*skills[：:]\s*([^\n]+)/);
  if (!m) return null;
  const skills = [...m[1].matchAll(/`?([\w-]+-skill)\.md`?/g)].map(x => x[1]);
  return [...new Set(skills)].sort();
}

function listDevAdapters(baseDir) {
  if (!existsSync(baseDir)) return [];
  return readdirSync(baseDir, { withFileTypes: true })
    .filter(d => d.isDirectory() && d.name.startsWith('dev-'))
    .map(d => ({ name: d.name, dir: join(baseDir, d.name) }));
}

function checkAdapter(workflow, claudeAdp, codebuddyAdp, codexAdp, opts) {
  const issues = [];
  const expectedName = `dev-${workflow}`;
  const expectedSkills = [...SKILL_MAP[workflow]].sort();

  const sides = [{ label: '.agents', adp: codexAdp, active: true }];
  if (opts.checkClaude) sides.push({ label: 'Claude', adp: claudeAdp, active: true });
  if (opts.checkCodeBuddy) sides.push({ label: 'CodeBuddy', adp: codebuddyAdp, active: true });

  for (const s of sides) {
    if (!s.adp) {
      issues.push(`[缺失] ${s.label} adapter (${expectedName}) 不存在`);
      continue;
    }
    const name = extractFrontmatterName(s.adp.content);
    if (name !== expectedName) {
      issues.push(`[${s.label} name] 期望 "${expectedName}"，实际 "${name}"`);
    }
    const wf = extractWorkflowRef(s.adp.content);
    if (wf !== workflow) {
      issues.push(`[${s.label} workflow] 期望 workflows/${workflow}.md，实际 "${wf}"`);
    }
    const skills = extractMustReadSkills(s.adp.content);
    if (!skills || JSON.stringify(skills) !== JSON.stringify(expectedSkills)) {
      issues.push(`[${s.label} 必读 skills] 期望 [${expectedSkills.join(', ')}]，实际 [${skills ? skills.join(', ') : '无'}]`);
    }
    const keywords = NON_CODING_WORKFLOWS.has(workflow) ? NON_CODING_KEYWORDS : REQUIRED_KEYWORDS;
    const missing = keywords.filter(k => !s.adp.content.includes(k));
    if (missing.length) {
      issues.push(`[${s.label} 核心约束] 缺失关键词: ${missing.join(', ')}`);
    }
  }
  return issues;
}

function main() {
  const claudeAdapters = listDevAdapters(CLAUDE_DIR);
  const codebuddyAdapters = listDevAdapters(CODEBUDDY_DIR);
  const codexAdapters = listDevAdapters(CODEX_DIR);
  const checkClaude = REQUIRE_CLAUDE || claudeAdapters.length > 0;
  const checkCodeBuddy = REQUIRE_CODEBUDDY || codebuddyAdapters.length > 0;

  const claudeMap = new Map(claudeAdapters.map(a => [a.name, a.dir]));
  const codebuddyMap = new Map(codebuddyAdapters.map(a => [a.name, a.dir]));
  const codexMap = new Map(codexAdapters.map(a => [a.name, a.dir]));

  let totalIssues = 0;
  const report = [];

  for (const workflow of Object.keys(SKILL_MAP)) {
    const name = `dev-${workflow}`;
    const issues = checkAdapter(
      workflow,
      claudeMap.has(name) ? readAdapter(claudeMap.get(name)) : null,
      codebuddyMap.has(name) ? readAdapter(codebuddyMap.get(name)) : null,
      codexMap.has(name) ? readAdapter(codexMap.get(name)) : null,
      { checkClaude, checkCodeBuddy },
    );
    if (issues.length) {
      totalIssues += issues.length;
      report.push(`\n▶ ${name} (${issues.length} 个问题)`, ...issues.map(i => `  ${i}`));
    } else {
      report.push(`✓ ${name} 一致`);
    }
  }

  console.log('=== Adapter 一致性校验（sync-adapters · dev-*）===');
  console.log(`Claude: ${claudeAdapters.length}；CodeBuddy: ${codebuddyAdapters.length}；.agents: ${codexAdapters.length}`);
  console.log(report.join('\n'));

  if (totalIssues > 0) {
    console.log(`\n✗ 发现 ${totalIssues} 处漂移。`);
    process.exit(1);
  }
  console.log('\n✓ 全部 dev-* adapter 与单一事实源一致。');
}

main();
