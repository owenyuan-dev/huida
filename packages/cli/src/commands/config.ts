import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';
import type { ChunkStrategy, CLIConfig, ParseEngine, SecurityLevel } from '../types/config';

const ALLOWED_PARSE_ENGINES = new Set<ParseEngine>(['smart_auto', 'pymupdf', 'vision_ocr']);
const ALLOWED_CHUNK_STRATEGIES = new Set<ChunkStrategy>(['parent_child', 'recursive', 'contextual']);
const POSITIVE_INT_RE = /^\d+$/;

export const configCommand = new Command('config')
  .description('查看或修改 huida-cli 配置')
  .addCommand(
    new Command('set')
      .description('设置配置项')
      .argument('<key>', '配置键（apiEndpoint/adminApiKey/defaultKbId/defaultSecurityLevel/defaultParseEngine/defaultChunkStrategy/timeout）')
      .argument('<value>', '配置值')
      .action((key: string, value: string) => {
        const manager = new ConfigManager();
        const cfg = manager.getConfig();
        if (!Object.prototype.hasOwnProperty.call(cfg, key)) {
          console.error(chalk.red(`未知配置项: ${key}`));
          process.exit(1);
        }

        if (key === 'apiEndpoint') {
          try {
            new URL(value);
          } catch {
            console.error(chalk.red('apiEndpoint 必须是合法的 HTTP(S) URL'));
            process.exit(1);
          }
          manager.set('apiEndpoint', value);
        } else if (key === 'defaultKbId') {
          if (!POSITIVE_INT_RE.test(value) || Number(value) < 1) {
            console.error(chalk.red('defaultKbId 必须为正整数'));
            process.exit(1);
          }
          manager.set('defaultKbId', Number(value));
        } else if (key === 'defaultSecurityLevel') {
          if (!['1', '2', '3'].includes(value)) {
            console.error(chalk.red('defaultSecurityLevel 必须为 1、2 或 3'));
            process.exit(1);
          }
          manager.set('defaultSecurityLevel', Number(value) as SecurityLevel);
        } else if (key === 'timeout') {
          if (!POSITIVE_INT_RE.test(value) || Number(value) < 1000) {
            console.error(chalk.red('timeout 必须为 >= 1000 的整数（毫秒）'));
            process.exit(1);
          }
          manager.set('timeout', Number(value));
        } else if (key === 'defaultParseEngine') {
          if (!ALLOWED_PARSE_ENGINES.has(value as ParseEngine)) {
            console.error(chalk.red('defaultParseEngine 必须为 smart_auto | pymupdf | vision_ocr'));
            process.exit(1);
          }
          manager.set('defaultParseEngine', value as ParseEngine);
        } else if (key === 'defaultChunkStrategy') {
          if (!ALLOWED_CHUNK_STRATEGIES.has(value as ChunkStrategy)) {
            console.error(chalk.red('defaultChunkStrategy 必须为 parent_child | recursive | contextual'));
            process.exit(1);
          }
          manager.set('defaultChunkStrategy', value as ChunkStrategy);
        } else if (key === 'adminApiKey') {
          console.warn(chalk.yellow('提示：建议优先通过 HUIDA_ADMIN_API_KEY 环境变量注入密钥，避免命令行历史留痕'));
          manager.set('adminApiKey', value);
        } else {
          manager.set(key as keyof CLIConfig, value as never);
        }
        console.log(chalk.green(`已更新 ${key}`));
      })
  )
  .addCommand(
    new Command('list').description('列出全部配置（敏感字段自动脱敏）').action(() => {
      const cfg = new ConfigManager().getConfig();
      for (const [key, value] of Object.entries(cfg)) {
        const display = key === 'adminApiKey' && value ? '***REDACTED***' : String(value ?? '');
        console.log(`  ${chalk.cyan(key)}: ${display}`);
      }
    })
  )
  .addCommand(
    new Command('reset').description('重置为默认配置').action(() => {
      new ConfigManager().reset();
      console.log(chalk.green('配置已重置为默认值'));
    })
  );
