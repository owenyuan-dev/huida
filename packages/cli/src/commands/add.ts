import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';
import { FileProcessor } from '../utils/file-processor';
import type { ChunkStrategy, DedupStrategy, ParseEngine, SecurityLevel } from '../types/config';

const POSITIVE_INT_RE = /^\d+$/;
const PARSE_ENGINES = new Set<ParseEngine>(['smart_auto', 'pymupdf', 'vision_ocr']);
const CHUNK_STRATEGIES = new Set<ChunkStrategy>(['parent_child', 'recursive', 'contextual']);
const DEDUP_STRATEGIES = new Set<DedupStrategy>(['skip', 'replace', 'allow']);

export const addCommand = new Command('add')
  .description('批量上传 PDF / DOCX / XLSX / MD / TXT 文档到 Huida 知识库')
  .argument('<paths...>', '文件或目录路径')
  .option('-r, --recursive', '递归扫描目录', false)
  .option('--kb-id <id>', '目标知识库 ID')
  .option('--security-level <level>', '文档密级：1=公开, 2=内部, 3=机密')
  .option('--parse-engine <engine>', '解析引擎：smart_auto | pymupdf | vision_ocr')
  .option('--chunk-strategy <strategy>', '分块策略：parent_child | recursive | contextual')
  .option('--dedup <strategy>', '去重策略：skip | replace | allow', 'skip')
  .option('--async', '后台异步解析入库', false)
  .action(async (paths: string[], options: Record<string, unknown>) => {
    const spinner = ora('正在扫描待上传文档...').start();
    try {
      const config = new ConfigManager().getConfig();
      const apiClient = new APIClient(config);

      let kbId = config.defaultKbId;
      if (options.kbId !== undefined) {
        const rawKb = String(options.kbId);
        if (!POSITIVE_INT_RE.test(rawKb) || Number(rawKb) < 1) {
          spinner.fail(chalk.red('--kb-id 必须为正整数'));
          process.exit(1);
        }
        kbId = Number(rawKb);
      }

      let securityLevel: SecurityLevel = config.defaultSecurityLevel;
      if (options.securityLevel !== undefined) {
        const rawSec = String(options.securityLevel);
        if (!['1', '2', '3'].includes(rawSec)) {
          spinner.fail(chalk.red('--security-level 必须为 1（公开）、2（内部）或 3（机密）'));
          process.exit(1);
        }
        securityLevel = Number(rawSec) as SecurityLevel;
      }

      const parseEngine = (options.parseEngine ? String(options.parseEngine) : config.defaultParseEngine) as ParseEngine;
      if (!PARSE_ENGINES.has(parseEngine)) {
        spinner.fail(chalk.red('--parse-engine 必须为 smart_auto | pymupdf | vision_ocr'));
        process.exit(1);
      }

      const chunkStrategy = (
        options.chunkStrategy ? String(options.chunkStrategy) : config.defaultChunkStrategy
      ) as ChunkStrategy;
      if (!CHUNK_STRATEGIES.has(chunkStrategy)) {
        spinner.fail(chalk.red('--chunk-strategy 必须为 parent_child | recursive | contextual'));
        process.exit(1);
      }

      const dedupStrategy = String(options.dedup || 'skip') as DedupStrategy;
      if (!DEDUP_STRATEGIES.has(dedupStrategy)) {
        spinner.fail(chalk.red('--dedup 必须为 skip | replace | allow'));
        process.exit(1);
      }

      const files = FileProcessor.collectFiles(paths, Boolean(options.recursive));
      if (files.length === 0) {
        spinner.warn('未找到支持的文件（支持 .pdf / .docx / .xlsx / .md / .txt）');
        return;
      }

      spinner.info(`共发现 ${files.length} 个文件，目标知识库 KB #${kbId}，密级 L${securityLevel}`);
      let succeeded = 0;
      let skipped = 0;
      let failed = 0;

      for (const filePath of files) {
        spinner.start(`上传解析: ${filePath}`);
        try {
          const res = await apiClient.uploadFile(filePath, {
            kbId,
            securityLevel,
            parseEngine,
            chunkStrategy,
            dedupStrategy,
            asyncMode: Boolean(options.async)
          });
          if (res.deduplicated) {
            skipped += 1;
            spinner.info(chalk.yellow(`去重跳过: ${res.filename}`));
          } else {
            succeeded += 1;
            spinner.succeed(
              chalk.green(
                `入库完成: ${res.filename}${res.child_count != null ? ` (${res.child_count} 切片)` : ''}`
              )
            );
          }
        } catch (err: unknown) {
          failed += 1;
          const msg = err instanceof Error ? err.message : String(err);
          spinner.fail(chalk.red(`上传失败: ${filePath} - ${msg}`));
        }
      }

      console.log(
        chalk.blue(`\n灌库汇总：成功 ${succeeded}，去重跳过 ${skipped}，失败 ${failed}`)
      );
      if (failed > 0) {
        process.exit(1);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      spinner.fail(chalk.red(`添加文档失败: ${msg}`));
      process.exit(1);
    }
  });
