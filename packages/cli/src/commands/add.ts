import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';
import { FileProcessor } from '../utils/file-processor';
import { DocumentInput } from '../types/config';

export const addCommand = new Command('add')
  .description('添加文档到知识库')
  .argument('<paths...>', '文件或目录路径')
  .option('-r, --recursive', '递归处理目录')
  .option('-t, --title <title>', '文档标题')
  .option('-c, --category <category>', '文档分类')
  .option('-l, --language <language>', '文档语言 (zh/en)')
  .option('--tags <tags>', '文档标签 (逗号分隔)')
  .option('--batch-size <size>', '批处理大小', '10')
  .action(async (paths: string[], options) => {
    const spinner = ora('处理文档中...').start();

    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);

      const batchSize = parseInt(options.batchSize, 10);
      let allDocuments: DocumentInput[] = [];

      // 处理所有路径
      for (const path of paths) {
        try {
          const fs = await import('fs-extra');
          const pathModule = await import('path');

          const stats = await fs.stat(path);
          let documents: DocumentInput[] = [];

          if (stats.isFile()) {
            spinner.text = `处理文件: ${path}`;
            documents = await FileProcessor.processFile(path);
          } else if (stats.isDirectory()) {
            spinner.text = `处理目录: ${path}`;
            documents = await FileProcessor.processDirectory(path, options.recursive);
          } else {
            spinner.warn(`跳过无效路径: ${path}`);
            continue;
          }

          // 添加通用元数据
          documents = documents.map(doc => ({
            ...doc,
            metadata: {
              ...doc.metadata,
              ...(options.title && { title: options.title }),
              ...(options.category && { category: options.category }),
              ...(options.language && { language: options.language }),
              ...(options.tags && { tags: options.tags.split(',').map(tag => tag.trim()) }),
              addedAt: new Date().toISOString()
            }
          }));

          allDocuments.push(...documents);
          spinner.succeed(`处理完成: ${path} (${documents.length}个文档)`);
          spinner.start();
        } catch (error) {
          spinner.fail(`处理失败: ${path} - ${error.message}`);
        }
      }

      if (allDocuments.length === 0) {
        spinner.warn('没有找到可处理的文档');
        return;
      }

      // 分批上传文档
      spinner.text = `上传文档到知识库... (${allDocuments.length}个文档)`;
      const uploadedIds: string[] = [];

      for (let i = 0; i < allDocuments.length; i += batchSize) {
        const batch = allDocuments.slice(i, i + batchSize);

        try {
          const result = await apiClient.addDocuments(batch);
          uploadedIds.push(...result.ids);

          spinner.text = `上传进度: ${Math.min(i + batchSize, allDocuments.length)}/${allDocuments.length}`;
        } catch (error) {
          spinner.fail(`批次上传失败: ${error.message}`);

          // 尝试单个上传失败的批次
          spinner.text = `尝试单个上传失败的文档...`;
          for (const doc of batch) {
            try {
              const result = await apiClient.addDocuments([doc]);
              uploadedIds.push(...result.ids);
            } catch (singleError) {
              spinner.warn(`跳过文档: ${doc.metadata?.title || '未知'} - ${singleError.message}`);
            }
          }
        }
      }

      spinner.succeed(chalk.green(`✅ 成功上传 ${uploadedIds.length} 个文档到知识库`));

      // 显示统计信息
      const stats = await apiClient.getStats();
      console.log(chalk.blue('📊 知识库统计:'));
      console.log(`  文档总数: ${chalk.cyan(stats.documentCount)}`);
      console.log(`  集合名称: ${chalk.cyan(stats.collectionName)}`);
    } catch (error) {
      spinner.fail(chalk.red('❌ 添加文档失败:'), error.message);
      process.exit(1);
    }
  });
