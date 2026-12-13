import { chmodSync, existsSync, readFileSync, writeFileSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';
import type { CLIConfig } from '../types/config';

const CONFIG_FILE = join(homedir(), '.huida-cli.json');

const DEFAULT_CONFIG: CLIConfig = {
  apiEndpoint: 'http://127.0.0.1:8000/api/v1',
  adminApiKey: '',
  defaultKbId: 1,
  defaultSecurityLevel: 1,
  defaultParseEngine: 'smart_auto',
  defaultChunkStrategy: 'parent_child',
  timeout: 60000
};

export class ConfigManager {
  private config: CLIConfig;

  constructor() {
    this.config = this.loadConfig();
  }

  private loadConfig(): CLIConfig {
    let loaded: Partial<CLIConfig> = {};
    try {
      if (existsSync(CONFIG_FILE)) {
        loaded = JSON.parse(readFileSync(CONFIG_FILE, 'utf-8')) as Partial<CLIConfig>;
      }
    } catch {
      // fall back to defaults
    }
    const merged: CLIConfig = { ...DEFAULT_CONFIG, ...loaded };
    // 允许通过环境变量覆盖敏感 Key，避免落盘明文凭证
    if (process.env.HUIDA_ADMIN_API_KEY) {
      merged.adminApiKey = process.env.HUIDA_ADMIN_API_KEY;
    }
    if (process.env.HUIDA_API_ENDPOINT) {
      merged.apiEndpoint = process.env.HUIDA_API_ENDPOINT;
    }
    return merged;
  }

  saveConfig(): void {
    writeFileSync(CONFIG_FILE, JSON.stringify(this.config, null, 2), {
      encoding: 'utf-8',
      mode: 0o600
    });
    try {
      chmodSync(CONFIG_FILE, 0o600);
    } catch {
      // ignore chmod failures on non-POSIX filesystems
    }
  }

  getConfig(): CLIConfig {
    return { ...this.config };
  }

  updateConfig(updates: Partial<CLIConfig>): void {
    this.config = { ...this.config, ...updates };
    this.saveConfig();
  }

  set<K extends keyof CLIConfig>(key: K, value: CLIConfig[K]): void {
    this.config[key] = value;
    this.saveConfig();
  }

  get<K extends keyof CLIConfig>(key: K): CLIConfig[K] {
    return this.config[key];
  }

  reset(): void {
    this.config = { ...DEFAULT_CONFIG };
    this.saveConfig();
  }

  getConfigPath(): string {
    return CONFIG_FILE;
  }
}
