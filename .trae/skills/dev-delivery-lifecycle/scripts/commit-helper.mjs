#!/usr/bin/env node
/**
 * Jira Delivery Lifecycle - 标准化提交助手（Node 版）
 *
 * 功能：
 * 1. 生成带 Jira 任务编号的标准 Commit Message（任务号前置，对齐 husky）
 * 2. 支持交互式和命令行两种模式
 *
 * 统计功能请使用 commit-tracker.mjs（基于 git log 扫描）
 *
 * 使用方式：
 *   # 交互式模式（推荐）
 *   pnpm commit:helper --task SAAS-4902-01
 *
 *   # 指定参数模式
 *   pnpm commit:helper --task SAAS-4902-01 --type feat --scope order "实现订单列表页"
 *
 *   # 管道方式直接提交
 *   pnpm commit:helper --task SAAS-4902-01 "描述" | git commit -F -
 */

import process, { stdin as input, stdout as output } from 'node:process';
import readline from 'node:readline/promises';

// ============================================================
// 配置常量
// ============================================================

/** Commit Message 类型映射 */
const COMMIT_TYPES = {
  feat: '新功能',
  fix: 'Bug修复',
  docs: '文档更新',
  style: '代码格式（不影响功能）',
  refactor: '重构（既不是新功能也不是修复）',
  perf: '性能优化',
  test: '测试相关',
  build: '构建系统或外部依赖变更',
  ci: 'CI配置与脚本',
  chore: '其他不修改源码或测试文件的变更',
};

/** Jira 任务编号正则（匹配如 SAAS-4902-01, PROJ-123 等） */
const JIRA_TASK_PATTERN = /^[A-Z]+-\d+(?:-\d+)?$/;

// ============================================================
// 核心功能函数
// ============================================================

/** 验证 Jira 任务编号格式 */
function validateTaskId(taskId) {
  return JIRA_TASK_PATTERN.test(taskId.toUpperCase());
}

/**
 * 生成标准格式的 Commit Message（任务号前置，对齐 husky）
 *
 * 格式：
 *   {TASK_ID} {type}({scope}): {description}
 *
 *   📝 Jira: https://jira.example.com/browse/{TASK_ID}
 *
 *   {body}
 *
 *   Co-Authored-By: {co_author}
 */
function generateCommitMessage({ taskId, commitType, scope, description, body = '', coAuthor = '' }) {
  const tid = taskId.toUpperCase();
  const ct = commitType.toLowerCase();

  // 构建标题行（任务号前置，对齐 husky <任务号> type(scope): <subject>）
  const title = scope ? `${tid} ${ct}(${scope}): ${description}` : `${tid} ${ct}: ${description}`;

  const lines = [title];

  // Jira 链接（从环境变量获取 Jira Base URL）
  const jiraBaseUrl = process.env.JIRA_BASE_URL || 'https://jira.example.com';
  lines.push('', `📝 Jira: ${jiraBaseUrl}/browse/${tid}`);

  if (body)
lines.push('', body);
  if (coAuthor)
lines.push('', `Co-Authored-By: ${coAuthor}`);

  return lines.join('\n');
}

/** 交互式收集提交信息 */
async function interactiveInput(taskId) {
  const rl = readline.createInterface({ input, output });

  console.log(`\n${'='.repeat(60)}`);
  console.log('🚀 Jira 交付流程 - 标准化提交助手');
  console.log('='.repeat(60));
  console.log(`\n当前任务: ${taskId.toUpperCase()}\n`);

  // 选择 commit type
  console.log('请选择提交类型:');
  for (const [key, desc] of Object.entries(COMMIT_TYPES)) {
    console.log(`  ${key.padEnd(10)} - ${desc}`);
  }

  let commitType = (await rl.question('\n类型 [feat]: ')).trim() || 'feat';
  if (!COMMIT_TYPES[commitType]) {
    console.log(`⚠️ 未知类型 '${commitType}'，将使用 'feat'`);
    commitType = 'feat';
  }

  const scope = (await rl.question('模块/作用域 [可选]: ')).trim();

  let description = (await rl.question('变更描述: ')).trim();
  while (!description) {
    console.log('❌ 变更描述不能为空');
    description = (await rl.question('变更描述: ')).trim();
  }

  // 可选：body（单行输入，回车跳过）
  const body = (await rl.question('\n详细说明 [可选，回车跳过]: ')).trim();

  // 可选：co-author
  const coAuthor = (await rl.question('合作者 Co-Authored-By [可选]: ')).trim();

  rl.close();

  return { taskId, commitType, scope, description, body, coAuthor };
}

// ============================================================
// 参数解析
// ============================================================

/** 解析命令行参数（支持 --flag value 与 positional description） */
function parseArgs(argv) {
  const args = { _: [], task: '', type: 'feat', scope: '', body: '', coAuthor: '', help: false };

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--task' || a === '-t')
args.task = argv[++i];
    else if (a === '--type' || a === '-T')
args.type = argv[++i];
    else if (a === '--scope' || a === '-s')
args.scope = argv[++i];
    else if (a === '--body' || a === '-b')
args.body = argv[++i];
    else if (a === '--co-author')
args.coAuthor = argv[++i];
    else if (a === '-h' || a === '--help')
args.help = true;
    else if (!a.startsWith('-'))
args._.push(a);
  }

  if (args._.length)
args.description = args._.join(' ');
  return args;
}

const HELP = `Jira 交付流程 - 标准化提交助手（生成带 Jira 编号的 Commit Message，任务号前置）

示例:
  pnpm commit:helper --task SAAS-4902-01                         # 交互式（推荐）
  pnpm commit:helper --task SAAS-4902-01 --type fix --scope auth "修复登录token过期问题"
  pnpm commit:helper --task SAAS-4902-01 "实现订单列表页" | git commit -F -

统计功能请使用: pnpm commit:tracker scan / report`;

// ============================================================
// 主程序
// ============================================================

async function main() {
  const args = parseArgs(process.argv.slice(2));

  if (args.help) {
    console.log(HELP);
    return 0;
  }

  // 必须提供 task_id
  if (!args.task) {
    console.error('❌ 使用提交助手时必须指定 --task 参数');
    console.error('   示例: pnpm commit:helper --task SAAS-4902-01');
    return 1;
  }

  // 验证 task_id 格式
  if (!validateTaskId(args.task)) {
    console.error(`❌ 错误的任务编号格式: ${args.task}`);
    console.error('   正确格式示例: SAAS-4902-01, PROJ-123, TASK-456');
    return 1;
  }

  // 收集提交信息
  const commitInfo = args.description
    ? {
        taskId: args.task,
        commitType: args.type,
        scope: args.scope,
        description: args.description,
        body: args.body,
        coAuthor: args.coAuthor,
      }
    : await interactiveInput(args.task);

  // 生成 Commit Message
  const message = generateCommitMessage(commitInfo);

  console.log(`\n${'='.repeat(60)}`);
  console.log('✅ 生成的 Commit Message：');
  console.log('='.repeat(60));
  console.log(`\n${message}\n`);

  // 输出使用提示
  console.log(`\n${'-'.repeat(60)}`);
  console.log('💡 使用方式：');
  console.log('-'.repeat(60));
  console.log(`
# 方式1: 复制上面的内容，手动执行 git commit
git commit -m "<粘贴上面的内容>"

# 方式2: 使用管道直接提交（推荐）
pnpm commit:helper --task ${commitInfo.taskId} "${commitInfo.description}" | git commit -F -

# 方式3: 写入临时文件后提交
pnpm commit:helper --task ${commitInfo.taskId} "${commitInfo.description}" > commit_msg.txt
git commit -F commit_msg.txt

# 📊 统计团队执行情况（基于 git log）
pnpm commit:tracker scan --count 100
pnpm commit:tracker report --output compliance_report.md
`);

  return 0;
}

main().then(code => process.exit(code));
