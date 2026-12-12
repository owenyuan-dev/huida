/**
 * sync-memory.mjs — memory 真源 ↔ Claude 私有路径（recall 镜像）同步
 *
 * 真源：.agents/memory/（进 git，团队共享，多工具可读）
 * 镜像：~/.claude/projects/<project-hash>/memory/（Claude Code recall 只认此写死路径）
 *
 * 关系等同 .agents/skills/dev-* → .claude/skills/dev-*：源进仓库，镜像是生成物。
 * 正向同步（真源 → 镜像）在 setup-adapters.mjs 完成；本脚本负责**反向回流**与**一致性校验**。
 *
 * 模式：
 *   默认（反向回流）：镜像里真源缺失的 .md cp 回 .agents/memory/（兜底 Claude 误写私有路径）
 *   --check（校验）：对比两端 .md 文件集合，列漂移；exit 0=一致 / 1=漂移
 *
 * 用法：
 *   node scripts/ai-hooks/sync-memory.mjs          # 反向回流
 *   node scripts/ai-hooks/sync-memory.mjs --check  # 仅校验
 *
 * 容错：镜像路径不存在（新机器未跑 setup）时跳过，不报错。
 */

import { cpSync, existsSync, readdirSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { homedir } from 'node:os';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const MEMORY_SOURCE_DIR = join(ROOT, '.agents', 'memory');
const CHECK_ONLY = process.argv.includes('--check');

/**
 * 派生 Claude Code 私有 memory 路径。
 * Claude Code 把项目 cwd 绝对路径的每个非字母数字字符替换为 '-' 作为 project hash。
 * 例：/Users/foo/my-project → -Users-foo-my-project
 */
function deriveClaudeMemoryDir(root) {
  const hash = root.replace(/[^A-Za-z0-9]/g, '-');
  return join(homedir(), '.claude', 'projects', hash, 'memory');
}

const CLAUDE_MEMORY_DIR = deriveClaudeMemoryDir(ROOT);

function listMd(dir) {
  if (!existsSync(dir)) {
    return [];
  }
  return readdirSync(dir).filter(f => f.endsWith('.md')).sort();
}

function pullBack() {
  const mirror = listMd(CLAUDE_MEMORY_DIR);
  if (mirror.length === 0) {
    console.log('镜像路径无 .md 或不存在，无可回流。');
    return 0;
  }
  let pulled = 0;
  for (const file of mirror) {
    const srcFile = join(MEMORY_SOURCE_DIR, file);
    const mirrorFile = join(CLAUDE_MEMORY_DIR, file);
    const srcMtime = existsSync(srcFile) ? statSync(srcFile).mtimeMs : 0;
    const mirrorMtime = statSync(mirrorFile).mtimeMs;
    // 真源缺失，或镜像更新（Claude 误写私有路径后内容变化）→ 回流
    if (srcMtime === 0 || mirrorMtime > srcMtime) {
      cpSync(mirrorFile, srcFile);
      console.log(`  ✓ 回流: ${file}`);
      pulled += 1;
    }
  }
  console.log(`回流完成：${pulled} 个文件（镜像 → 真源）。`);
  return pulled;
}

function check() {
  const source = listMd(MEMORY_SOURCE_DIR);
  const mirror = listMd(CLAUDE_MEMORY_DIR);
  const sourceSet = new Set(source);
  const mirrorSet = new Set(mirror);

  const onlyMirror = mirror.filter(f => !sourceSet.has(f)); // 待回流
  const onlySource = source.filter(f => !mirrorSet.has(f)); // 待正向同步

  console.log('=== Memory 一致性校验（sync-memory --check）===');
  console.log(`真源 (.agents/memory/): ${source.length} 个 .md`);
  console.log(`镜像 (Claude 私有路径): ${mirror.length} 个 .md`);

  if (onlyMirror.length > 0) {
    console.log(`\n▶ 仅镜像有（待回流，跑 pnpm ai:memory-pull）:`);
    onlyMirror.forEach(f => console.log(`  ${f}`));
  }
  if (onlySource.length > 0) {
    console.log(`\n▶ 仅真源有（待正向同步，跑 pnpm ai:setup-adapters）:`);
    onlySource.forEach(f => console.log(`  ${f}`));
  }

  if (onlyMirror.length === 0 && onlySource.length === 0) {
    console.log('\n✓ 两端文件集合一致。');
    process.exit(0);
  }
  else {
    console.log(`\n✗ 发现漂移：待回流 ${onlyMirror.length}，待同步 ${onlySource.length}。`);
    process.exit(1);
  }
}

function main() {
  if (!existsSync(MEMORY_SOURCE_DIR)) {
    console.error(`memory 真源不存在: ${MEMORY_SOURCE_DIR}`);
    process.exit(1);
  }
  console.log(`真源: ${MEMORY_SOURCE_DIR.replace(ROOT + '\\', '')}`);
  console.log(`镜像: ${CLAUDE_MEMORY_DIR.replace(homedir(), '~')}`);

  if (CHECK_ONLY) {
    check();
    return;
  }
  pullBack();
}

main();
