import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import ora, { type Ora } from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

const POSITIVE_INT_RE = /^\d+$/;

export const clearCommand = new Command('clear')
  .description('按知识库 ID 清空该知识库下的全部文档')
  .requiredOption('--kb-id <id>', '要清空的知识库 ID（正整数）')
  .option('-f, --force', '跳过二次确认', false)
  .action(async (options: Record<string, unknown>) => {
    let spinner: Ora | null = null;
    try {
      const rawKb = String(options.kbId ?? '');
      if (!POSITIVE_INT_RE.test(rawKb) || Number(rawKb) < 1) {
        console.error(chalk.red('请提供有效的正整数 --kb-id'));
        process.exit(1);
      }
      const kbId = Number(rawKb);

      const apiClient = new APIClient(new ConfigManager().getConfig());
      const docs = await apiClient.listDocuments(kbId);
      if (docs.length === 0) {
        console.log(chalk.yellow(`知识库 #${kbId} 下无待删除文档`));
        return;
      }

      if (!options.force) {
        const { confirmText } = await inquirer.prompt<{ confirmText: string }>([
          {
            type: 'input',
            name: 'confirmText',
            message: `将永久删除知识库 #${kbId} 下的 ${docs.length} 个文档，请输入 CLEAR 确认:`
          }
        ]);
        if (confirmText !== 'CLEAR') {
          console.log(chalk.yellow('清空操作已取消'));
          return;
        }
      }

      spinner = ora(`正在清空知识库 #${kbId}...`).start();
      let deleted = 0;
      const failed: Array<{ id: number; reason: string }> = [];

      for (const doc of docs) {
        spinner.text = `正在删除文档 #${doc.id} (${doc.filename})...`;
        try {
          await apiClient.removeDocument(doc.id);
          deleted += 1;
        } catch (err: unknown) {
          failed.push({ id: doc.id, reason: err instanceof Error ? err.message : String(err) });
        }
      }

      if (failed.length === 0) {
        spinner.succeed(chalk.green(`已清空知识库 #${kbId} 的 ${deleted} 个文档`));
      } else {
        spinner.fail(chalk.red(`清空未完全成功：已删 ${deleted}，失败 ${failed.length}`));
        for (const item of failed) {
          console.error(chalk.red(`  - #${item.id}: ${item.reason}`));
        }
        process.exit(1);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      if (spinner?.isSpinning) {
        spinner.fail(chalk.red(`清空失败: ${msg}`));
      } else {
        console.error(chalk.red(`清空失败: ${msg}`));
      }
      process.exit(1);
    }
  });
