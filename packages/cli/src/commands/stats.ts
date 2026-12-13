import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

export const statsCommand = new Command('stats')
  .description('查看 Huida 企业知识库列表与文档统计')
  .option('--format <format>', '输出格式：table | json', 'table')
  .action(async (options: Record<string, unknown>) => {
    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);
      const stats = await apiClient.getStats();

      if (options.format === 'json') {
        console.log(JSON.stringify(stats, null, 2));
        return;
      }

      console.log(chalk.green('\nHuida 知识库统计:\n'));
      console.log(`知识库总数: ${chalk.cyan(stats.kbCount)}`);
      console.log(`文档总数:   ${chalk.cyan(stats.documentCount)}`);
      console.log(`切片总数:   ${chalk.cyan(stats.chunkCount)}`);

      if (stats.knowledgeBases.length > 0) {
        console.log(chalk.blue('\n知识库明细:'));
        for (const kb of stats.knowledgeBases) {
          console.log(
            `  #${kb.id} ${chalk.cyan(kb.name)} [部门: ${kb.department_code}] - ${kb.doc_count} 文档 / ${kb.chunk_count} 切片`
          );
        }
      }
      console.log(chalk.gray(`\n当前 API 端点: ${config.apiEndpoint}`));
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error(chalk.red(`获取统计信息失败: ${msg}`));
      process.exit(1);
    }
  });
