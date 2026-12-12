import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import ora from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

export const removeCommand = new Command('remove')
  .description('从知识库中删除文档')
  .argument('[ids...]', '要删除的文档ID')
  .option('-s, --search <query>', '通过搜索选择要删除的文档')
  .option('-f, --force', '强制删除，不询问确认')
  .action(async (ids: string[], options) => {
    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);

      let documentsToDelete: string[] = [];

      // 如果提供了搜索查询，先搜索然后选择
      if (options.search) {
        console.log(chalk.blue(`🔍 搜索要删除的文档: "${options.search}"`));

        const result = await apiClient.searchDocuments(options.search, {
          topK: 20,
          similarityThreshold: 0.5
        });

        if (result.documents.length === 0) {
          console.log(chalk.yellow('没有找到相关文档'));
          return;
        }

        // 让用户选择要删除的文档
        const { selectedIds } = await inquirer.prompt([
          {
            type: 'checkbox',
            name: 'selectedIds',
            message: '选择要删除的文档:',
            choices: result.documents.map(doc => ({
              name: `${doc.metadata?.title || doc.id} (相似度: ${(doc.score * 100).toFixed(1)}%)`,
              value: doc.id,
              short: doc.metadata?.title || doc.id
            }))
          }
        ]);

        documentsToDelete = selectedIds;
      } else if (ids.length > 0) {
        documentsToDelete = ids;
      } else {
        console.error(chalk.red('❌ 请提供文档ID或使用搜索选项'));
        process.exit(1);
      }

      if (documentsToDelete.length === 0) {
        console.log(chalk.yellow('没有选择要删除的文档'));
        return;
      }

      // 确认删除
      if (!options.force) {
        const { confirmed } = await inquirer.prompt([
          {
            type: 'confirm',
            name: 'confirmed',
            message: `确定要删除 ${documentsToDelete.length} 个文档吗？此操作不可恢复。`,
            default: false
          }
        ]);

        if (!confirmed) {
          console.log(chalk.yellow('删除操作已取消'));
          return;
        }
      }

      // 执行删除
      const spinner = ora('删除文档中...').start();

      try {
        await apiClient.removeDocuments(documentsToDelete);
        spinner.succeed(chalk.green(`✅ 成功删除 ${documentsToDelete.length} 个文档`));
      } catch (error) {
        spinner.fail(chalk.red('❌ 删除文档失败:'), error.message);
        process.exit(1);
      }

      // 显示更新后的统计信息
      const stats = await apiClient.getStats();
      console.log(chalk.blue('📊 更新后的知识库统计:'));
      console.log(`  文档总数: ${chalk.cyan(stats.documentCount)}`);
      console.log(`  集合名称: ${chalk.cyan(stats.collectionName)}`);
    } catch (error) {
      console.error(chalk.red('❌ 删除操作失败:'), error.message);
      process.exit(1);
    }
  });
