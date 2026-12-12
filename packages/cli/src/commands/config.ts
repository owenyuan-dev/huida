import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';

export const configCommand = new Command('config')
  .description('管理CLI配置')
  .addCommand(
    new Command('set')
      .description('设置配置项')
      .argument('<key>', '配置键')
      .argument('<value>', '配置值')
      .action(async (key: string, value: string) => {
        try {
          const configManager = new ConfigManager();
          const config = configManager.getConfig();

          // 类型转换
          let parsedValue: any = value;
          if (['defaultBatchSize', 'timeout'].includes(key)) {
            parsedValue = parseInt(value, 10);
          }

          configManager.set(key as keyof typeof config, parsedValue);
          console.log(chalk.green(`✓ 配置项 ${key} 已设置为: ${parsedValue}`));
        } catch (error) {
          console.error(chalk.red('✗ 设置配置失败:'), error.message);
          process.exit(1);
        }
      })
  )
  .addCommand(
    new Command('get')
      .description('获取配置项')
      .argument('<key>', '配置键')
      .action(async (key: string) => {
        try {
          const configManager = new ConfigManager();
          const value = configManager.get(key as any);
          console.log(chalk.blue(`${key}:`), value);
        } catch (error) {
          console.error(chalk.red('✗ 获取配置失败:'), error.message);
          process.exit(1);
        }
      })
  )
  .addCommand(
    new Command('list').description('显示所有配置').action(async () => {
      try {
        const configManager = new ConfigManager();
        const config = configManager.getConfig();

        console.log(chalk.blue('当前配置:'));
        Object.entries(config).forEach(([key, value]) => {
          console.log(`  ${chalk.cyan(key)}: ${value}`);
        });
      } catch (error) {
        console.error(chalk.red('✗ 获取配置失败:'), error.message);
        process.exit(1);
      }
    })
  )
  .addCommand(
    new Command('reset').description('重置为默认配置').action(async () => {
      try {
        const configManager = new ConfigManager();
        configManager.reset();
        console.log(chalk.green('✓ 配置已重置为默认值'));
      } catch (error) {
        console.error(chalk.red('✗ 重置配置失败:'), error.message);
        process.exit(1);
      }
    })
  );
