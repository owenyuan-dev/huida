#!/usr/bin/env node
/**
 * doctor.mjs — AI Engineering Harness 一键体检工具（零依赖）
 *
 * 检查项目内 AAIF Harness 的完整健康状态：
 *   1. Node.js 版本（要求 >= 20）
 *   2. 根 AGENTS.md 与 .agents/stack-profile.json 完整性（无占位符残留）
 *   3. 一级 AAIF Skills 与旧版残留检测
 *   4. 四阶段确定性 Hooks 接线（.claude/settings.json / .codex/hooks.json）
 *   5. Adapter 一致性（sync-adapters.mjs）
 *   6. 规则防漂移巡检（check-ai-rules.mjs）与 .agents/.scaffold 状态
 *   7. Skill 软链有效性（.agents/skills、.claude/skills 的悬空链接）
 *   8. 契约同步门禁（contract-sync.mjs --check，未启用则跳过）
 *
 * 用法：
 *   node scripts/ai-hooks/doctor.mjs [--cwd=<dir>] [--json]
 */
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const CWD_ARG = process.argv.find(a => a.startsWith('--cwd='))?.slice('--cwd='.length);
const ROOT = CWD_ARG ? resolve(CWD_ARG) : resolve(join(__dirname, '..', '..'));
const JSON_OUT = process.argv.includes('--json');

const EXPECTED_CLAUDE_HOOKS = [
  { event: 'PreToolUse', script: 'scripts/ai-hooks/pre-tool-guard.mjs' },
  { event: 'UserPromptSubmit', script: 'scripts/ai-hooks/scan-sensitive.mjs' },
  { event: 'PostToolUse', script: 'scripts/ai-hooks/post-edit-check.mjs' },
  { event: 'Stop', script: 'scripts/ai-hooks/stop-validate.mjs' },
];

function checkNodeVersion() {
  const major = Number(process.versions.node.split('.')[0]);
  if (major >= 20) {
    return { id: 'node', status: 'pass', detail: `Node.js v${process.versions.node} (>= 20)` };
  }
  return { id: 'node', status: 'fail', detail: `Node.js v${process.versions.node} 过旧，请升级至 >= 20` };
}

function checkAgentsAndProfile() {
  const results = [];
  const agentsPath = join(ROOT, 'AGENTS.md');
  if (!existsSync(agentsPath)) {
    results.push({ id: 'agents-md', status: 'fail', detail: '缺少根目录 AGENTS.md' });
  } else {
    const text = readFileSync(agentsPath, 'utf-8');
    const start = text.indexOf('<!-- STACK_SKILLS_START -->');
    const end = text.indexOf('<!-- STACK_SKILLS_END -->');
    const stackSection = start !== -1 && end > start ? text.slice(start, end) : text;
    if (/<[A-Z][A-Z0-9_]{2,}>/.test(stackSection)) {
      results.push({ id: 'agents-md', status: 'fail', detail: 'AGENTS.md 动态栈区残留未替换占位符' });
    } else {
      const lines = text.split(/\r?\n/).length;
      results.push({ id: 'agents-md', status: 'pass', detail: `AGENTS.md 正常（${lines} 行，无占位符残留）` });
    }
  }

  const profilePath = join(ROOT, '.agents', 'stack-profile.json');
  let profile = null;
  if (!existsSync(profilePath)) {
    results.push({ id: 'stack-profile', status: 'fail', detail: '缺少 .agents/stack-profile.json' });
  } else {
    try {
      profile = JSON.parse(readFileSync(profilePath, 'utf-8'));
      const flavors = Array.isArray(profile.flavors) ? profile.flavors.join(', ') : '(无)';
      const tools = Array.isArray(profile.tools) ? profile.tools.join(', ') : 'claude';
      results.push({
        id: 'stack-profile',
        status: 'pass',
        detail: `profile=${profile.profile ?? 'standard'} | tools=${tools} | flavors=[${flavors}]`,
      });
    } catch {
      results.push({ id: 'stack-profile', status: 'fail', detail: '.agents/stack-profile.json JSON 解析失败' });
    }
  }
  return { results, profile };
}

function checkSkillsLayout() {
  const skillsDir = join(ROOT, '.agents', 'skills');
  if (!existsSync(skillsDir)) {
    return { id: 'skills', status: 'fail', detail: '缺少 .agents/skills/ 目录' };
  }
  const entries = readdirSync(skillsDir, { withFileTypes: true }).map(e => {
    const full = join(skillsDir, e.name);
    let stat = null;
    try { stat = statSync(full); } catch { stat = null; }
    return { name: e.name, isDir: Boolean(stat?.isDirectory()), isFile: Boolean(stat?.isFile()) };
  });
  const aaifSkills = entries.filter(e => e.isDir && existsSync(join(skillsDir, e.name, 'SKILL.md')));
  const legacyFlat = entries.filter(e => e.isFile && e.name.endsWith('.md') && e.name !== 'README.md');
  const hasCore = existsSync(join(skillsDir, 'core'));

  if (aaifSkills.length === 0) {
    return { id: 'skills', status: 'fail', detail: '.agents/skills/ 下未发现一级 <name>/SKILL.md' };
  }
  if (hasCore || legacyFlat.length > 0) {
    return {
      id: 'skills',
      status: 'warn',
      detail: `已装 ${aaifSkills.length} 个一级 Skill，但检测到旧版残留（${hasCore ? 'core/ ' : ''}${legacyFlat.length ? `${legacyFlat.length} 个扁平 .md` : ''}），建议用 --upgrade --prune-legacy 清理`,
    };
  }
  return { id: 'skills', status: 'pass', detail: `${aaifSkills.length} 个一级 AAIF Skill，结构整洁` };
}

function checkSkillLinks() {
  const skillDirs = [
    { label: '.agents/skills', dir: join(ROOT, '.agents', 'skills') },
    { label: '.claude/skills', dir: join(ROOT, '.claude', 'skills') },
  ];
  const broken = [];
  let links = 0;
  for (const { label, dir } of skillDirs) {
    if (!existsSync(dir)) continue;
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (!entry.isSymbolicLink()) continue;
      links++;
      const full = join(dir, entry.name);
      let valid = false;
      try {
        valid = statSync(full).isDirectory() && existsSync(join(full, 'SKILL.md'));
      } catch {
        valid = false;
      }
      if (!valid) broken.push(`${label}/${entry.name}`);
    }
  }
  if (broken.length > 0) {
    return {
      id: 'skill-links',
      status: 'fail',
      detail: `${broken.length} 个悬空 Skill 软链：${broken.join('、')}（目标缺失，请修复链接或改用 ai:install-global-skills）`,
    };
  }
  if (links === 0) {
    return { id: 'skill-links', status: 'pass', detail: '未使用 Skill 软链（跳过）' };
  }
  return { id: 'skill-links', status: 'pass', detail: `${links} 个 Skill 软链全部有效` };
}

function checkHooksWiring(profile) {
  const tools = Array.isArray(profile?.tools) ? profile.tools : ['claude'];
  const hooksExpected = profile?.hooksEnabled !== false && tools.includes('claude');
  if (!hooksExpected) {
    return { id: 'hooks', status: 'pass', detail: '当前配置未启用 Claude Hooks（跳过检查）' };
  }
  const settingsPath = join(ROOT, '.claude', 'settings.json');
  if (!existsSync(settingsPath)) {
    return {
      id: 'hooks',
      status: 'warn',
      detail: '未找到 .claude/settings.json（确定性 Hooks 未接线；重跑 init-template --upgrade --hooks 可自动无损合并）',
    };
  }
  let settings;
  try {
    settings = JSON.parse(readFileSync(settingsPath, 'utf-8'));
  } catch {
    return { id: 'hooks', status: 'fail', detail: '.claude/settings.json JSON 解析失败' };
  }

  const missingHooks = [];
  const missingScripts = [];
  for (const req of EXPECTED_CLAUDE_HOOKS) {
    const groups = settings?.hooks?.[req.event];
    const wired = Array.isArray(groups) && groups.some(g =>
      Array.isArray(g?.hooks) && g.hooks.some(h => typeof h?.command === 'string' && h.command.includes(req.script)),
    );
    if (!wired) missingHooks.push(req.event);
    if (!existsSync(join(ROOT, req.script))) missingScripts.push(req.script);
  }

  if (missingScripts.length > 0) {
    return { id: 'hooks', status: 'fail', detail: `Hook 脚本缺失: ${missingScripts.join(', ')}` };
  }
  if (missingHooks.length > 0) {
    return {
      id: 'hooks',
      status: 'warn',
      detail: `.claude/settings.json 缺少事件接线: ${missingHooks.join(', ')}（可跑 init-template --upgrade --hooks 补齐）`,
    };
  }
  return { id: 'hooks', status: 'pass', detail: '4 阶段确定性 Hooks 已全部接线并存在（PreToolUse / UserPromptSubmit / PostToolUse / Stop）' };
}

function checkProjectFacts() {
  const scaffold = existsSync(join(ROOT, '.agents', '.scaffold'));
  const overview = join(ROOT, '.agents', 'project', 'overview.md');
  const conventions = join(ROOT, '.agents', 'project', 'conventions.md');
  if (!existsSync(overview) || !existsSync(conventions)) {
    return { id: 'project-facts', status: 'warn', detail: '缺少 .agents/project/overview.md 或 conventions.md' };
  }
  if (scaffold) {
    return {
      id: 'project-facts',
      status: 'warn',
      detail: '处于脚手架模式（.agents/.scaffold 存在）；按实际项目填完 .agents/project/ 后删除该文件即转硬门禁',
    };
  }
  return { id: 'project-facts', status: 'pass', detail: '项目事实源已就位（硬门禁模式）' };
}

function runSubCheck(id, relScript, args = [], label = relScript) {
  const abs = join(ROOT, relScript);
  if (!existsSync(abs)) {
    return { id, status: 'warn', detail: `脚本不存在：${relScript}` };
  }
  const r = spawnSync(process.execPath, [abs, ...args], { cwd: ROOT, encoding: 'utf-8' });
  const summaryLine = (r.stdout + '\n' + r.stderr)
    .split(/\r?\n/)
    .map(l => l.trim())
    .filter(Boolean)
    .pop() || '';
  if (r.status === 0) {
    return { id, status: 'pass', detail: `${label} 通过${summaryLine ? `（${summaryLine}）` : ''}` };
  }
  return { id, status: 'fail', detail: `${label} 未通过（exit ${r.status}）${summaryLine ? `：${summaryLine}` : ''}` };
}

function main() {
  if (!existsSync(join(ROOT, '.agents')) && existsSync(join(ROOT, 'shared', 'AGENTS.md'))) {
    console.log('[ai:doctor] 母仓模式：请在 init 后的目标项目根运行，或传入 --cwd=<目标项目路径>。');
    process.exit(0);
  }

  const checks = [];
  checks.push(checkNodeVersion());
  const { results: apResults, profile } = checkAgentsAndProfile();
  checks.push(...apResults);
  checks.push(checkSkillsLayout());
  checks.push(checkSkillLinks());
  checks.push(checkHooksWiring(profile));
  checks.push(checkProjectFacts());
  checks.push(runSubCheck('sync-adapters', 'scripts/ai-hooks/sync-adapters.mjs', [], 'Adapter 一致性'));
  checks.push(runSubCheck('check-rules', 'scripts/check-ai-rules.mjs', [], '规则防漂移'));
  if (existsSync(join(ROOT, 'scripts', 'contract-sync.mjs'))) {
    checks.push(runSubCheck('contract-sync', 'scripts/contract-sync.mjs', ['--check'], '契约同步'));
  }

  const fails = checks.filter(c => c.status === 'fail').length;
  const warns = checks.filter(c => c.status === 'warn').length;

  if (JSON_OUT) {
    console.log(JSON.stringify({ root: ROOT, pass: fails === 0, fails, warns, checks }, null, 2));
    process.exit(fails > 0 ? 1 : 0);
  }

  console.log('=== AI Harness 体检报告（ai:doctor）===');
  console.log(`目标仓库: ${ROOT}\n`);
  const icon = { pass: '✓', warn: '⚠', fail: '✗' };
  for (const c of checks) {
    console.log(`  ${icon[c.status]} [${c.id}] ${c.detail}`);
  }
  console.log(`\n汇总：pass=${checks.length - fails - warns}，warn=${warns}，fail=${fails}`);
  if (fails > 0) {
    console.error('\n✗ 体检未通过，请按上述失败项修复后重跑。');
    process.exit(1);
  }
  console.log('\n✓ AI Harness 体检通过。');
}

main();
