/**
 * AI Chat Backend CLI
 * 知识库管理命令行工具
 */

export { ConfigManager } from './utils/config';
export { APIClient } from './utils/api';
export { FileProcessor } from './utils/file-processor';

export type { CLIConfig, DocumentMetadata, DocumentInput, SearchResult } from './types/config';

// 版本信息
export const VERSION = '1.0.0';
