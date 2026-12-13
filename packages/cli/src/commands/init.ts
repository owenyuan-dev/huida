import { Command } from 'commander';
import chalk from 'chalk';
import inquirer from 'inquirer';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';
import type { SecurityLevel } from '../types/config';

export const initCommand = new Command('init')
  .description('交互式初始化 huida-cli 配置')
  .action(async () => {
    try {
      const configManager = new ConfigManager();
      const current = configManager.getConfig();

      const answers = await inquirer.prompt<{
        apiEndpoint: string;
        adminApiKey: string;
        defaultKbId: string;
        defaultSecurityLevel: SecurityLevel;
      }>([
        {
          type: 'input',
          name: 'apiEndpoint',
          message: '请输入 Huida FastAPI 地址:',
          default: current.apiEndpoint,
          validate: (input: string) => {
            try {
              new URL(input.trim());
              return true;
            } catch {
              return '请输入合法的 HTTP(S) URL';
            }
          }
        },
        {
          type: 'password',
          name: 'adminApiKey',
          message: current.adminApiKey
            ? '请输入新的 X-Admin-Key（直接回车保留当前已保存密钥）:'
            : '请输入管理员 X-Admin-Key（未开启鉴权可留空）:',
          mask: '*'
        },
        {
          type: 'input',
          name: 'defaultKbId',
          message: '默认知识库 ID（正整数）:',
          default: String(current.defaultKbId),
          validate: (input: string) => (/^\d+$/.test(input.trim()) && Number(input.trim()) >= 1 ? true : '请输入正整数')
        },
        {
          type: 'list',
          name: 'defaultSecurityLevel',
          message: '默认上传文档密级:',
          choices: [
            { name: 'L1 公开（全员可检索）', value: 1 },
            { name: 'L2 内部（本部门员工）', value: 2 },
            { name: 'L3 机密（主管/财务/管理员）', value: 3 }
          ],
          default: current.defaultSecurityLevel
        }
      ]);

      configManager.updateConfig({
        apiEndpoint: answers.apiEndpoint.trim(),
        adminApiKey: answers.adminApiKey ? answers.adminApiKey.trim() : current.adminApiKey,
        defaultKbId: Number(answers.defaultKbId.trim()),
        defaultSecurityLevel: answers.defaultSecurityLevel
      });
      console.log(chalk.green(`配置已保存至 ${configManager.getConfigPath()} (权限 0600)`));

      try {
        const stats = await new APIClient(configManager.getConfig()).getStats();
        console.log(chalk.green(`连接成功：当前共 ${stats.kbCount} 个知识库 / ${stats.documentCount} 篇文档`));
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        console.log(chalk.yellow(`连接测试未通过（稍后可检查服务状态）: ${msg}`));
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error(chalk.red(`初始化失败: ${msg}`));
      process.exit(1);
    }
  });
