import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';
import type { RetrievalMode } from '../types/config';

const POSITIVE_INT_RE = /^\d+$/;
const RETRIEVAL_MODES = new Set<RetrievalMode>(['hybrid', 'dense', 'bm25']);

export const searchCommand = new Command('search')
  .description('调用 /api/v1/debug/retrieve 调试检索命中切片')
  .argument('<query>', '检索问题')
  .option('--kb-ids <ids>', '限定知识库 ID（逗号分隔，例如 1,2）')
  .option('-n, --top-n <number>', '精排返回条数', '5')
  .option('-m, --mode <mode>', '检索模式：hybrid | dense | bm25', 'hybrid')
  .option('--no-rerank', '关闭 Cross-Encoder 精排')
  .option('--format <format>', '输出格式：table | json', 'table')
  .action(async (query: string, options: Record<string, unknown>) => {
    try {
      const config = new ConfigManager().getConfig();
      const apiClient = new APIClient(config);

      let kbIds: number[] | undefined;
      if (options.kbIds !== undefined) {
        const rawParts = String(options.kbIds)
          .split(',')
          .map(s => s.trim())
          .filter(Boolean);
        const invalid = rawParts.filter(p => !POSITIVE_INT_RE.test(p) || Number(p) < 1);
        if (invalid.length > 0) {
          console.error(chalk.red(`--kb-ids 包含非法数字: ${invalid.join(', ')}`));
          process.exit(1);
        }
        kbIds = rawParts.map(Number);
      }

      const rawTopN = String(options.topN ?? '5');
      if (!POSITIVE_INT_RE.test(rawTopN) || Number(rawTopN) < 1) {
        console.error(chalk.red('--top-n 必须为正整数'));
        process.exit(1);
      }

      const mode = String(options.mode || 'hybrid') as RetrievalMode;
      if (!RETRIEVAL_MODES.has(mode)) {
        console.error(chalk.red('--mode 必须为 hybrid | dense | bm25'));
        process.exit(1);
      }

      const result = await apiClient.searchDocuments(query, {
        kbIds,
        topN: Number(rawTopN),
        retrievalMode: mode,
        useRerank: options.rerank !== false
      });

      if (options.format === 'json') {
        console.log(JSON.stringify(result, null, 2));
        return;
      }

      console.log(
        chalk.blue(
          `\n检索问题: "${query}" (BM25=${result.bm25Backend}, TopScore=${result.topScore ?? '-'}, 拒答=${result.isRefused})\n`
        )
      );
      if (result.candidates.length === 0) {
        console.log(chalk.yellow('未检索到相关文档片段'));
        return;
      }

      result.candidates.forEach((cand, idx) => {
        const score = cand.rerank_score ?? cand.rrf_score;
        console.log(chalk.cyan(`${idx + 1}. ${cand.filename} (第 ${cand.page_no} 页 · KB #${cand.kb_id})`));
        console.log(chalk.gray(`   章节: ${cand.heading_path || '-'} | 分数: ${score != null ? score.toFixed(4) : '-'}`));
        const preview = cand.content.replace(/\s+/g, ' ').slice(0, 180);
        console.log(chalk.gray(`   摘要: ${preview}\n`));
      });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error(chalk.red(`检索失败: ${msg}`));
      process.exit(1);
    }
  });
