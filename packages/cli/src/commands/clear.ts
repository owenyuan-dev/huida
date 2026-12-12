import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import ora from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

export const clearCommand = new Command('clear')
  .description('清空知识库')
  .option('-f, --force', '强制清空，不询问确认')
  .action(async options => {
    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);

      console.log(chalk.red('⚠️  警告: 此操作将清空整个知识库，删除所有文档！'));

      // 获取当前统计信息
      const stats = await apiClient.getStats();
      console.log(chalk.blue(`当前知识库包含 ${stats.documentCount} 个文档`));

      // 确认清空操作
      if (!options.force) {
        const answers = await inquirer.prompt([
          {
            type: 'confirm',
            name: 'confirmed',
            message: `确定要清空知识库吗？这将删除所有 ${stats.documentCount} 个文档，且操作不可恢复。`,
            default: false
          },
          {
            type: 'input',
            name: 'confirmText',
            message: '请输入 "CLEAR" 确认操作:',
            when: answers => answers.confirmed,
            validate: input => {
              if (input !== 'CLEAR') {
                return '请输入 "CLEAR" 来确认清空操作';
              }
              return true;
            }
          }
        ]);

        if (!answers.confirmed || answers.confirmText !== 'CLEAR') {
          console.log(chalk.yellow('清空操作已取消'));
          return;
        }
      }

      // 执行清空操作
      const spinner = ora('清空知识库中...').start();

      try {
        await apiClient.clearKnowledgeBase();
        spinner.succeed(chalk.green('✅ 知识库已清空'));
      } catch (error) {
        spinner.fail(chalk.red('❌ 清空知识库失败:'), error.message);
        process.exit(1);
      }

      // 验证清空结果
      const newStats = await apiClient.getStats();
      console.log(chalk.blue('\n清空后的统计信息:'));
      console.log(`文档总数: ${chalk.cyan(newStats.documentCount)}`);
      console.log(`集合名称: ${chalk.cyan(newStats.collectionName)}`);

      if (newStats.documentCount === 0) {
        console.log(chalk.green('✅ 知识库已成功清空'));
      } else {
        console.log(chalk.yellow('⚠️  知识库可能未完全清空，请检查'));
      }
    } catch (error) {
      console.error(chalk.red('❌ 清空操作失败:'), error.message);
      process.exit(1);
    }
  });
