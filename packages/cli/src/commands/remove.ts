import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import ora, { type Ora } from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

const POSITIVE_INT_RE = /^\d+$/;

export const removeCommand = new Command('remove')
  .description('按文档 ID 删除知识库文档及其全部向量索引')
  .argument('<ids...>', '要删除的文档 ID（正整数）')
  .option('-f, --force', '跳过二次确认', false)
  .action(async (ids: string[], options: Record<string, unknown>) => {
    let spinner: Ora | null = null;
    try {
      const invalid = ids.filter(id => !POSITIVE_INT_RE.test(id) || Number(id) < 1);
      if (invalid.length > 0) {
        console.error(chalk.red(`包含非法的文档 ID（必须为正整数）: ${invalid.join(', ')}`));
        process.exit(1);
      }
      const docIds = Array.from(new Set(ids.map(id => Number(id))));

      if (!options.force) {
        const { confirmed } = await inquirer.prompt<{ confirmed: boolean }>([
          {
            type: 'confirm',
            name: 'confirmed',
            message: `确定删除 ${docIds.length} 个文档（ID: ${docIds.join(', ')}）？此操作不可恢复。`,
            default: false
          }
        ]);
        if (!confirmed) {
          console.log(chalk.yellow('删除操作已取消'));
          return;
        }
      }

      const apiClient = new APIClient(new ConfigManager().getConfig());
      spinner = ora('正在删除文档...').start();
      const succeeded: number[] = [];
      const failed: Array<{ id: number; reason: string }> = [];

      for (const id of docIds) {
        spinner.text = `正在删除文档 #${id}...`;
        try {
          await apiClient.removeDocument(id);
          succeeded.push(id);
        } catch (err: unknown) {
          failed.push({ id, reason: err instanceof Error ? err.message : String(err) });
        }
      }

      if (failed.length === 0) {
        spinner.succeed(chalk.green(`成功删除 ${succeeded.length} 个文档`));
      } else {
        spinner.fail(chalk.red(`删除完成：成功 ${succeeded.length} 个，失败 ${failed.length} 个`));
        for (const item of failed) {
          console.error(chalk.red(`  - #${item.id}: ${item.reason}`));
        }
        process.exit(1);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      if (spinner?.isSpinning) {
        spinner.fail(chalk.red(`删除文档失败: ${msg}`));
      } else {
        console.error(chalk.red(`删除文档失败: ${msg}`));
      }
      process.exit(1);
    }
  });
