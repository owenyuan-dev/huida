#!/usr/bin/env node
/**
 * Jira Delivery Lifecycle - 提交记录追踪工具（Node 版）
 *
 * 功能：
 * 1. 扫描 Git 历史记录，检测是否包含 Jira 任务编号（任务号前置格式）
 * 2. 生成团队流程执行报告
 * 3. 识别未遵循规范的提交
 * 4. 支持按开发者、时间范围筛选
 *
 * 使用方式：
 *   pnpm commit:tracker scan --count 100
 *   pnpm commit:tracker scan --author "Zhang San"
 *   pnpm commit:tracker scan --since "2026-07-01" --until "2026-07-25"
 *   pnpm commit:tracker report --output compliance_report.md
 *   pnpm commit:tracker export --format json > data.json
 */

import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import process from 'node:process';

// ============================================================
// 配置常量
// ============================================================

/** Jira 任务编号正则（匹配 Commit Message 中的编号，全局） */
const JIRA_ID_PATTERN = /\b([A-Z]+-\d+(?:-\d+)?)\b/g;

/** 标准 Commit Message 格式检测（任务号前置：TASK-ID type(scope): desc） */
const STANDARD_FORMAT_PATTERN = /^[A-Z]+-\d+(?:-\d+)?\s+(?:feat|fix|docs|style|refactor|perf|test|build|ci|chore)(?:\([^)]+\))?:/;

/** 输出目录 */
const OUTPUT_DIR = '.jira-delivery/reports';

// ============================================================
// Git 操作函数
// ============================================================

/** 执行 Git 命令并返回结果（数组参数，不经 shell，避免 Windows 对 % | 的解析） */
function runGit(args) {
  try {
    return execFileSync('git', args, { encoding: 'utf-8', maxBuffer: 10 * 1024 * 1024 }).trim();
  }
 catch {
    console.error(`❌ Git 命令执行失败: git ${args.join(' ')}`);
    return '';
  }
}

/** 获取 Git 提交历史 */
function getCommits({ count = 100, author = '', since = '', until = '' } = {}) {
  const args = ['log', `-${count}`, '--pretty=format:%H|%h|%an|%ae|%aI|%s'];
  if (author)
args.push(`--author=${author}`);
  if (since)
args.push(`--since=${since}`);
  if (until)
args.push(`--until=${until}`);

  const output = runGit(args);
  if (!output)
return [];

  const commits = [];
  for (const line of output.split('\n')) {
    if (!line.trim())
continue;
    const parts = line.split('|');
    if (parts.length >= 6) {
      const [fullHash, shortHash, authorName, authorEmail, date, subject] = parts;
      const jiraIds = [...subject.matchAll(JIRA_ID_PATTERN)].map(m => m[1]);
      commits.push({
        hash: shortHash,
        fullHash,
        author: authorName,
        email: authorEmail,
        date,
        subject,
        jiraIds,
        hasJiraId: jiraIds.length > 0,
        isStandardFormat: STANDARD_FORMAT_PATTERN.test(subject),
      });
    }
  }
  return commits;
}

// ============================================================
// 分析函数
// ============================================================

/** 分析提交合规性 */
function analyzeCompliance(commits) {
  if (!commits.length) {
    return {
      totalCommits: 0,
      compliantCommits: 0,
      nonCompliantCommits: 0,
      complianceRate: 0,
      developers: {},
      issues: [],
    };
  }

  const total = commits.length;
  const compliant = commits.filter(c => c.hasJiraId && c.isStandardFormat).length;
  const nonCompliant = total - compliant;

  const developers = {};
  const issues = [];

  for (const c of commits) {
    const dev = c.author;
    if (!developers[dev]) {
      developers[dev] = { name: dev, total: 0, compliant: 0, nonCompliant: 0, tasks: new Set(), commits: [] };
    }
    const d = developers[dev];
    d.total += 1;

    if (c.hasJiraId && c.isStandardFormat) {
      d.compliant += 1;
      c.jiraIds.forEach(tid => d.tasks.add(tid));
    }
 else {
      d.nonCompliant += 1;
      const issue = { hash: c.hash, author: c.author, date: c.date, subject: c.subject, reasons: [] };
      if (!c.hasJiraId)
issue.reasons.push('缺少 Jira 任务编号');
      if (!c.isStandardFormat)
issue.reasons.push('Commit Message 格式不符合规范');
      issues.push(issue);
    }

    d.commits.push(c);
  }

  // Set → Array
  for (const dev of Object.keys(developers)) {
    developers[dev].tasks = [...developers[dev].tasks];
  }

  const complianceRate = total > 0 ? Math.round((compliant / total) * 1000) / 10 : 0;

  return {
    totalCommits: total,
    compliantCommits: compliant,
    nonCompliantCommits: nonCompliant,
    complianceRate,
    developers,
    issues,
    analyzedAt: new Date().toISOString(),
  };
}

/** 生成 Markdown 合规性报告 */
function generateComplianceReport(analysis, extraInfo = {}) {
  const L = [];
  L.push('# Jira 交付流程合规性报告');
  L.push('');
  L.push(`**生成时间**: ${analysis.analyzedAt || new Date().toISOString()}`);
  if (extraInfo.since)
L.push(`**起始日期**: ${extraInfo.since}`);
  if (extraInfo.until)
L.push(`**截止日期**: ${extraInfo.until}`);
  if (extraInfo.author)
L.push(`**筛选作者**: ${extraInfo.author}`);
  L.push('');

  const rate = analysis.complianceRate || 0;
  const total = analysis.totalCommits || 0;
  const compliant = analysis.compliantCommits || 0;
  const nonCompliant = analysis.nonCompliantCommits || 0;

  const status = rate >= 90 ? '✅ 优秀' : rate >= 70 ? '⚠️ 良好' : rate >= 50 ? '🔶 需改进' : '❌ 需重视';

  L.push('## 📊 总览仪表盘');
  L.push('');
  L.push('| 指标 | 数值 | 状态 |');
  L.push('|------|------|------|');
  L.push(`| 总提交数 | **${total}** | - |`);
  L.push(`| 合规提交 | ${compliant} | ✅ |`);
  L.push(`| 不合规提交 | ${nonCompliant} | ⚠️ |`);
  L.push(`| **合规率** | **${rate}%** | **${status}** |`);
  L.push('');

  const developers = analysis.developers || {};
  if (Object.keys(developers).length) {
    L.push('## 👥 开发者执行排名');
    L.push('');
    L.push('| 排名 | 开发者 | 提交数 | 合规数 | 合规率 | 关联任务数 | 状态 |');
    L.push('|------|--------|--------|--------|--------|-----------|------|');

    const ranked = Object.values(developers).sort((a, b) => b.compliant - a.compliant || b.total - a.total);
    ranked.forEach((dev, idx) => {
      const t = dev.total;
      const c = dev.compliant;
      const r = t > 0 ? Math.round((c / t) * 1000) / 10 : 0;
      const flag = r >= 90 ? '🌟' : r >= 70 ? '✅' : r >= 50 ? '⚠️' : '❌';
      L.push(`| ${idx + 1} | ${dev.name} | ${t} | ${c} | ${r}% | ${dev.tasks.length} | ${flag} |`);
    });
    L.push('');
  }

  const issues = analysis.issues || [];
  if (issues.length) {
    L.push('## 🚨 不合规提交清单');
    L.push('');
    L.push(`共 **${issues.length}** 条不合规提交：`);
    L.push('');
    L.push('| Hash | 作者 | 日期 | Commit Message | 问题原因 |');
    L.push('|------|------|------|---------------|----------|');

    issues.slice(0, 50).forEach((issue) => {
      const subject = issue.subject.length > 60 ? `${issue.subject.slice(0, 60)}...` : issue.subject;
      L.push(`| \`${issue.hash}\` | ${issue.author} | ${issue.date.slice(0, 10)} | ${subject} | ${issue.reasons.join(', ')} |`);
    });

    if (issues.length > 50) {
      L.push(`| ... | ... | ... | 还有 ${issues.length - 50} 条 | ... |`);
    }
    L.push('');
  }

  L.push('## 💡 改进建议');
  L.push('');
  if (rate < 90) {
    L.push('### 流程执行优化');
    L.push('');
    L.push('1. **使用标准化提交助手**');
    L.push('   ```bash');
    L.push('   pnpm commit:helper --task SAAS-XXXX-NN');
    L.push('   ```');
    L.push('');
    L.push('2. **Code Review 时强制检查**');
    L.push('   - MR/PR 模板中添加 Jira 编号必填项');
    L.push('   - Reviewer 拒绝无 Jira 编号的合并请求');
    L.push('');
    L.push('3. **定期生成报告公示**');
    L.push('   ```bash');
    L.push('   pnpm commit:tracker report');
    L.push('   ```');
    L.push('');
  }

  const lowDevs = Object.entries(developers).filter(([, info]) => info.total > 0 && info.compliant / info.total < 0.7);
  if (lowDevs.length) {
    L.push('### 需要关注的开发者');
    L.push('');
    lowDevs
      .sort(([, a], [, b]) => a.compliant / a.total - b.compliant / b.total)
      .forEach(([name, info]) => {
        const r = Math.round((info.compliant / info.total) * 1000) / 10;
        L.push(`- **${name}**: 合规率 ${r}%（${info.compliant}/${info.total}）`);
      });
    L.push('');
  }

  L.push('---');
  L.push('*报告由 `commit-tracker.mjs` 自动生成*');

  return L.join('\n');
}

// ============================================================
// 参数解析
// ============================================================

function parseArgs(argv) {
  const command = argv[0] && !argv[0].startsWith('-') ? argv[0] : '';
  const rest = command ? argv.slice(1) : argv;
  const opts = { command, count: null, author: '', since: '', until: '', json: false, output: '', format: 'json', help: false };

  for (let i = 0; i < rest.length; i++) {
    const a = rest[i];
    if (a === '--count' || a === '-c')
opts.count = Number.parseInt(rest[++i], 10);
    else if (a === '--author' || a === '-a')
opts.author = rest[++i];
    else if (a === '--since')
opts.since = rest[++i];
    else if (a === '--until')
opts.until = rest[++i];
    else if (a === '--json')
opts.json = true;
    else if (a === '--output' || a === '-o')
opts.output = rest[++i];
    else if (a === '--format' || a === '-f')
opts.format = rest[++i];
    else if (a === '-h' || a === '--help')
opts.help = true;
  }
  return opts;
}

const HELP = `Jira 交付流程 - 提交记录追踪工具

示例:
  pnpm commit:tracker scan --count 100
  pnpm commit:tracker scan --author "Zhang San"
  pnpm commit:tracker scan --since "2026-07-01" --until "2026-07-25"
  pnpm commit:tracker report --output compliance_report.md
  pnpm commit:tracker export --format json`;

// ============================================================
// 主程序
// ============================================================

function main() {
  const args = parseArgs(process.argv.slice(2));

  if (!args.command || args.help) {
    console.log(HELP);
    return 0;
  }

  // scan 子命令
  if (args.command === 'scan') {
    console.log('\n🔍 正在扫描 Git 提交历史...\n');

    const commits = getCommits({
      count: args.count || 100,
      author: args.author,
      since: args.since,
      until: args.until,
    });

    if (!commits.length) {
      console.log('❌ 未找到符合条件的提交');
      return 1;
    }

    const analysis = analyzeCompliance(commits);

    if (args.json) {
      console.log(JSON.stringify(analysis, null, 2));
    }
 else {
      console.log('='.repeat(60));
      console.log('📊 合规性分析结果');
      console.log('='.repeat(60));
      console.log(`\n总提交数: ${analysis.totalCommits}`);
      console.log(`合规提交: ${analysis.compliantCommits} ✅`);
      console.log(`不合规提交: ${analysis.nonCompliantCommits} ❌`);
      console.log(`合规率: ${analysis.complianceRate}%\n`);

      console.log('-'.repeat(40));
      console.log('👥 开发者排行:');
      console.log('-'.repeat(40));

      const devs = Object.values(analysis.developers).sort(
        (a, b) => b.compliant / Math.max(b.total, 1) - a.compliant / Math.max(a.total, 1),
      );
      for (const dev of devs) {
        const r = Math.round((dev.compliant / Math.max(dev.total, 1)) * 1000) / 10;
        const flag = r >= 80 ? '✅' : r >= 50 ? '⚠️' : '❌';
        console.log(`  ${flag} ${dev.name.padEnd(20)} ${String(dev.compliant).padStart(3)}/${String(dev.total).padStart(3)} (${r.toFixed(1).padStart(5)}%)`);
      }
    }
    return 0;
  }

  // report 子命令
  if (args.command === 'report') {
    console.log('📝 正在生成合规性报告...\n');

    const commits = getCommits({
      count: args.count || 200,
      author: args.author,
      since: args.since,
      until: args.until,
    });

    const analysis = analyzeCompliance(commits);
    const report = generateComplianceReport(analysis, { since: args.since, until: args.until, author: args.author });

    const ts = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 15);
    const output = args.output || join(OUTPUT_DIR, `compliance_report_${ts}.md`);

    mkdirSync(OUTPUT_DIR, { recursive: true });
    writeFileSync(output, report, 'utf-8');

    console.log(`✅ 报告已生成: ${output}`);
    console.log(`\n报告预览:\n${'='.repeat(60)}\n`);
    console.log(report.slice(0, 2000));
    if (report.length > 2000)
console.log(`\n... (共 ${report.length} 字符，请查看完整报告)`);
    return 0;
  }

  // export 子命令
  if (args.command === 'export') {
    console.log(`📤 正在导出数据（格式: ${args.format}）...\n`);

    const commits = getCommits({ count: args.count || 500 });
    let output;

    if (args.format === 'json') {
      output = JSON.stringify(commits, null, 2);
    }
 else {
      // CSV 格式
      const header = 'hash,author,date,subject,jira_ids,has_jira_id,is_standard_format';
      const rows = commits.map(c =>
        [c.hash, c.author, c.date, c.subject, c.jiraIds.join(';'), c.hasJiraId, c.isStandardFormat]
          .map(v => `"${String(v).replace(/"/g, '""')}"`)
          .join(','),
      );
      output = [header, ...rows].join('\n');
    }

    const outputFile = args.output || `commit_data_${new Date().toISOString().slice(0, 10)}.${args.format}`;
    writeFileSync(outputFile, output, 'utf-8');

    console.log(`✅ 数据已导出: ${outputFile}`);
    console.log(`   共 ${commits.length} 条提交记录`);
    return 0;
  }

  console.log(HELP);
  return 0;
}

main();
