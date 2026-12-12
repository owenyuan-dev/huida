import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

export const statsCommand = new Command('stats')
  .description('显示知识库统计信息')
  .option('--format <format>', '输出格式 (table/json)', 'table')
  .action(async options => {
    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);

      console.log(chalk.blue('📊 获取知识库统计信息...'));

      const stats = await apiClient.getStats();

      if (options.format === 'json') {
        console.log(JSON.stringify(stats, null, 2));
        return;
      }

      console.log(chalk.green('\n知识库统计信息:\n'));
      console.log(`文档总数: ${chalk.cyan(stats.documentCount)}`);
      console.log(`集合名称: ${chalk.cyan(stats.collectionName)}`);

      // 显示配置信息
      const currentConfig = configManager.getConfig();
      console.log(chalk.green('\n当前配置:\n'));
      console.log(`API端点: ${chalk.cyan(currentConfig.apiEndpoint)}`);
      console.log(`默认语言: ${chalk.cyan(currentConfig.defaultLanguage)}`);
      console.log(`批处理大小: ${chalk.cyan(currentConfig.defaultBatchSize)}`);
      console.log(`超时时间: ${chalk.cyan(currentConfig.timeout)}ms`);

      console.log(chalk.green('\n连接状态:'));
      try {
        // 再次测试连接以显示当前状态
        await apiClient.getStats();
        console.log(`${chalk.green('✅')} API连接正常`);
      } catch (error) {
        console.log(`${chalk.red('❌')} API连接失败: ${error.message}`);
      }
    } catch (error) {
      console.error(chalk.red('❌ 获取统计信息失败:'), error.message);
      process.exit(1);
    }
  });
