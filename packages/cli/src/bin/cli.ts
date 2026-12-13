#!/usr/bin/env node

import { Command } from 'commander';
import chalk from 'chalk';
import { initCommand } from '../commands/init';
import { addCommand } from '../commands/add';
import { searchCommand } from '../commands/search';
import { removeCommand } from '../commands/remove';
import { statsCommand } from '../commands/stats';
import { clearCommand } from '../commands/clear';
import { configCommand } from '../commands/config';

const VERSION = '2.0.0';

const program = new Command();

program
  .name('huida-cli')
  .description('Huida（慧答）v2 企业内网知识库批量灌库与检索调试工具')
  .version(VERSION);

program.addCommand(initCommand);
program.addCommand(addCommand);
program.addCommand(searchCommand);
program.addCommand(removeCommand);
program.addCommand(statsCommand);
program.addCommand(clearCommand);
program.addCommand(configCommand);

process.on('uncaughtException', error => {
  console.error(chalk.red('未捕获异常:'), error.message);
  process.exit(1);
});

process.on('unhandledRejection', reason => {
  console.error(chalk.red('未处理的异步异常:'), reason);
  process.exit(1);
});

program.parse();

if (!process.argv.slice(2).length) {
  program.outputHelp();
}
