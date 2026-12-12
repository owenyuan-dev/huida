import { Command } from 'commander';
import chalk from 'chalk';
import { ConfigManager } from '../utils/config';
import { APIClient } from '../utils/api';

export const searchCommand = new Command('search')
  .description('搜索知识库中的文档')
  .argument('<query>', '搜索查询')
  .option('-k, --top-k <number>', '返回结果数量', '5')
  .option('-t, --threshold <number>', '相似度阈值', '0.7')
  .option('-l, --language <language>', '语言过滤 (zh/en)')
  .option('--format <format>', '输出格式 (table/json)', 'table')
  .action(async (query: string, options) => {
    try {
      const configManager = new ConfigManager();
      const config = configManager.getConfig();
      const apiClient = new APIClient(config);

      const searchOptions = {
        topK: parseInt(options.topK, 10),
        similarityThreshold: parseFloat(options.threshold),
        ...(options.language && { languageFilter: [options.language] })
      };

      console.log(chalk.blue(`🔍 搜索: "${query}"`));

      const result = await apiClient.searchDocuments(query, searchOptions);

      if (result.documents.length === 0) {
        console.log(chalk.yellow('没有找到相关文档'));
        return;
      }

      if (options.format === 'json') {
        console.log(JSON.stringify(result, null, 2));
        return;
      }

      // 表格格式输出
      console.log(chalk.green(`\n找到 ${result.documents.length} 个相关文档 (总共 ${result.totalFound} 个):\n`));

      result.documents.forEach((doc, index) => {
        console.log(chalk.cyan(`${index + 1}. ${doc.metadata?.title || doc.id}`));
        console.log(chalk.gray(`   相似度: ${(doc.score * 100).toFixed(1)}%`));
        console.log(chalk.gray(`   来源: ${doc.metadata?.source || '未知'}`));

        if (doc.metadata?.category) {
          console.log(chalk.gray(`   分类: ${doc.metadata.category}`));
        }

        if (doc.metadata?.tags?.length) {
          console.log(chalk.gray(`   标签: ${doc.metadata.tags.join(', ')}`));
        }

        // 显示内容预览
        const preview = doc.content.length > 200 ? doc.content.substring(0, 200) + '...' : doc.content;
        console.log(chalk.gray(`   预览: ${preview.replace(/\n/g, ' ')}`));
        console.log('');
      });
    } catch (error) {
      console.error(chalk.red('❌ 搜索失败:'), error.message);
      process.exit(1);
    }
  });
