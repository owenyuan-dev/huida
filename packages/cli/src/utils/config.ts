import { readFileSync, writeFileSync, existsSync } from 'fs';
import { join } from 'path';
import { homedir } from 'os';
import { CLIConfig } from '../types/config';

const CONFIG_FILE = join(homedir(), '.ai-chat-config.json');

export class ConfigManager {
  private config: CLIConfig;

  constructor() {
    this.config = this.loadConfig();
  }

  private loadConfig(): CLIConfig {
    try {
      if (existsSync(CONFIG_FILE)) {
        const configData = readFileSync(CONFIG_FILE, 'utf-8');
        return JSON.parse(configData);
      }
    } catch (error) {
      console.warn('加载配置文件失败，使用默认配置');
    }

    // 默认配置
    return {
      apiEndpoint: 'http://localhost:3000/api',
      defaultLanguage: 'zh',
      defaultBatchSize: 10,
      timeout: 30000
    };
  }

  saveConfig(): void {
    try {
      writeFileSync(CONFIG_FILE, JSON.stringify(this.config, null, 2));
    } catch (error) {
      throw new Error(`保存配置文件失败: ${error.message}`);
    }
  }

  getConfig(): CLIConfig {
    return { ...this.config };
  }

  updateConfig(updates: Partial<CLIConfig>): void {
    this.config = { ...this.config, ...updates };
    this.saveConfig();
  }

  set(key: keyof CLIConfig, value: any): void {
    this.config[key] = value;
    this.saveConfig();
  }

  get(key: keyof CLIConfig): any {
    return this.config[key];
  }

  reset(): void {
    this.config = {
      apiEndpoint: 'http://localhost:3000/api',
      defaultLanguage: 'zh',
      defaultBatchSize: 10,
      timeout: 30000
    };
    this.saveConfig();
  }

  getConfigPath(): string {
    return CONFIG_FILE;
  }
}
