#!/usr/bin/env node

import { Command } from 'commander';
import chalk from 'chalk';
import { version } from '../package.json';
import { initCommand } from '../commands/init';
import { addCommand } from '../commands/add';
import { searchCommand } from '../commands/search';
import { removeCommand } from '../commands/remove';
import { statsCommand } from '../commands/stats';
import { clearCommand } from '../commands/clear';
import { configCommand } from '../commands/config';

const program = new Command();

program.name('ai-chat-cli').description('AI聊天后台知识库管理命令行工具').version(version);

// 添加子命令
program.addCommand(initCommand);
program.addCommand(addCommand);
program.addCommand(searchCommand);
program.addCommand(removeCommand);
program.addCommand(statsCommand);
program.addCommand(clearCommand);
program.addCommand(configCommand);

// 全局错误处理
program.exitOverride();

process.on('uncaughtException', error => {
  console.error(chalk.red('未捕获的异常:'), error.message);
  if (process.env.NODE_ENV === 'development') {
    console.error(error.stack);
  }
  process.exit(1);
});

process.on('unhandledRejection', (reason, promise) => {
  console.error(chalk.red('未处理的Promise拒绝:'), reason);
  process.exit(1);
});

// 解析命令行参数
program.parse();

// 如果没有提供任何命令，显示帮助
if (!process.argv.slice(2).length) {
  program.outputHelp();
}
