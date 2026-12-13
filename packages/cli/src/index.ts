/**
 * @huida/cli
 * Huida（慧答）v2 企业内网知识库批量灌库命令行工具
 */

export { ConfigManager } from './utils/config';
export { APIClient } from './utils/api';
export { FileProcessor, SUPPORTED_EXTENSIONS } from './utils/file-processor';

export type {
  CLIConfig,
  ChunkStrategy,
  DedupStrategy,
  DocumentSummary,
  KnowledgeBaseSummary,
  ParseEngine,
  RetrievalMode,
  RetrieveCandidate,
  SecurityLevel,
  UploadResult
} from './types/config';

export const VERSION = '2.0.0';
