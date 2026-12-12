import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import { ConfigManager } from '../utils/config';

export const initCommand = new Command('init')
  .description('初始化CLI配置')
  .option('-f, --force', '强制覆盖现有配置')
  .action(async options => {
    try {
      const configManager = new ConfigManager();
      const existingConfig = configManager.getConfig();

      if (existingConfig.apiEndpoint !== 'http://localhost:3000/api' && !options.force) {
        const { overwrite } = await inquirer.prompt([
          {
            type: 'confirm',
            name: 'overwrite',
            message: '配置文件已存在，是否要覆盖？',
            default: false
          }
        ]);

        if (!overwrite) {
          console.log(chalk.yellow('初始化已取消'));
          return;
        }
      }

      console.log(chalk.blue('🚀 初始化AI聊天CLI配置'));

      const answers = await inquirer.prompt([
        {
          type: 'input',
          name: 'apiEndpoint',
          message: '请输入API端点:',
          default: 'http://localhost:3000/api',
          validate: input => {
            if (!input.trim()) {
              return 'API端点不能为空';
            }
            try {
              new URL(input);
              return true;
            } catch {
              return '请输入有效的URL';
            }
          }
        },
        {
          type: 'password',
          name: 'apiKey',
          message: '请输入API密钥 (可选):',
          mask: '*'
        },
        {
          type: 'list',
          name: 'defaultLanguage',
          message: '选择默认语言:',
          choices: [
            { name: '中文', value: 'zh' },
            { name: '英文', value: 'en' }
          ],
          default: 'zh'
        },
        {
          type: 'number',
          name: 'defaultBatchSize',
          message: '默认批处理大小:',
          default: 10,
          validate: input => {
            if (input < 1 || input > 100) {
              return '批处理大小必须在1-100之间';
            }
            return true;
          }
        },
        {
          type: 'number',
          name: 'timeout',
          message: '请求超时时间 (毫秒):',
          default: 30000,
          validate: input => {
            if (input < 1000) {
              return '超时时间不能小于1000毫秒';
            }
            return true;
          }
        }
      ]);

      // 保存配置
      configManager.updateConfig(answers);

      console.log(chalk.green('✅ 配置初始化成功!'));
      console.log(chalk.gray(`配置文件位置: ${configManager.getConfigPath()}`));

      // 测试连接
      console.log(chalk.blue('🔍 测试API连接...'));
      try {
        const { APIClient } = await import('../utils/api');
        const apiClient = new APIClient(configManager.getConfig());
        await apiClient.getStats();
        console.log(chalk.green('✅ API连接测试成功'));
      } catch (error) {
        console.log(chalk.yellow('⚠️  API连接测试失败:'), error.message);
        console.log(chalk.gray('请检查API端点和密钥是否正确'));
      }
    } catch (error) {
      console.error(chalk.red('❌ 初始化失败:'), error.message);
      process.exit(1);
    }
  });
