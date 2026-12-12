import { readFileSync, statSync } from 'fs';
import { extname, basename } from 'path';
import * as csv from 'csv-parser';
import { DocumentInput } from '../types/config';

export class FileProcessor {
  static async processFile(filePath: string): Promise<DocumentInput[]> {
    const stats = statSync(filePath);
    if (!stats.isFile()) {
      throw new Error(`${filePath} 不是有效的文件`);
    }

    const ext = extname(filePath).toLowerCase();
    const fileName = basename(filePath, ext);

    switch (ext) {
      case '.txt':
        return this.processTextFile(filePath, fileName);
      case '.md':
        return this.processMarkdownFile(filePath, fileName);
      case '.json':
        return this.processJsonFile(filePath, fileName);
      case '.csv':
        return this.processCsvFile(filePath, fileName);
      case '.docx':
        return this.processDocxFile(filePath, fileName);
      case '.pdf':
        return this.processPdfFile(filePath, fileName);
      default:
        throw new Error(`不支持的文件格式: ${ext}`);
    }
  }

  static async processTextFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    const content = readFileSync(filePath, 'utf-8');
    return [
      {
        content: content.trim(),
        metadata: {
          title: fileName,
          source: filePath,
          category: 'text'
        }
      }
    ];
  }

  static async processMarkdownFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    const content = readFileSync(filePath, 'utf-8');
    return [
      {
        content: content.trim(),
        metadata: {
          title: fileName,
          source: filePath,
          category: 'markdown'
        }
      }
    ];
  }

  static async processJsonFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    const content = readFileSync(filePath, 'utf-8');
    try {
      const jsonData = JSON.parse(content);

      // 如果是数组，每个元素作为一个文档
      if (Array.isArray(jsonData)) {
        return jsonData.map((item, index) => ({
          content: typeof item === 'string' ? item : JSON.stringify(item),
          metadata: {
            title: `${fileName}_${index}`,
            source: filePath,
            category: 'json'
          }
        }));
      }

      // 如果是对象，转换为字符串
      return [
        {
          content: JSON.stringify(jsonData, null, 2),
          metadata: {
            title: fileName,
            source: filePath,
            category: 'json'
          }
        }
      ];
    } catch (error) {
      throw new Error(`JSON文件解析失败: ${error.message}`);
    }
  }

  static async processCsvFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    const fs = await import('fs');
    const documents: DocumentInput[] = [];

    return new Promise((resolve, reject) => {
      fs.createReadStream(filePath)
        .pipe(csv())
        .on('data', row => {
          // 将CSV行转换为文档
          const content = Object.values(row)
            .filter(value => value && value.toString().trim())
            .join(' ');

          if (content.trim()) {
            documents.push({
              content: content.trim(),
              metadata: {
                title: row.title || row.name || `${fileName}_${documents.length}`,
                source: filePath,
                category: 'csv',
                ...row
              }
            });
          }
        })
        .on('end', () => {
          resolve(documents);
        })
        .on('error', error => {
          reject(new Error(`CSV文件处理失败: ${error.message}`));
        });
    });
  }

  static async processDocxFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    try {
      const mammoth = await import('mammoth');
      const fs = await import('fs');
      const result = await mammoth.extractRawText({ buffer: fs.readFileSync(filePath) });

      return [
        {
          content: result.value.trim(),
          metadata: {
            title: fileName,
            source: filePath,
            category: 'docx'
          }
        }
      ];
    } catch (error) {
      throw new Error(`DOCX文件处理失败: ${error.message}`);
    }
  }

  static async processPdfFile(filePath: string, fileName: string): Promise<DocumentInput[]> {
    try {
      const pdfParse = await import('pdf-parse');
      const fs = await import('fs');
      const dataBuffer = fs.readFileSync(filePath);
      const data = await pdfParse(dataBuffer);

      return [
        {
          content: data.text.trim(),
          metadata: {
            title: fileName,
            source: filePath,
            category: 'pdf',
            pages: data.numpages
          }
        }
      ];
    } catch (error) {
      throw new Error(`PDF文件处理失败: ${error.message}`);
    }
  }

  static async processDirectory(dirPath: string, recursive: boolean = false): Promise<DocumentInput[]> {
    const fs = await import('fs-extra');
    const path = await import('path');

    const documents: DocumentInput[] = [];
    const entries = await fs.readdir(dirPath);

    for (const entry of entries) {
      const fullPath = path.join(dirPath, entry);
      const stats = await fs.stat(fullPath);

      if (stats.isFile() && this.isSupportedFile(entry)) {
        try {
          const fileDocs = await this.processFile(fullPath);
          documents.push(...fileDocs);
        } catch (error) {
          console.warn(`跳过文件 ${fullPath}: ${error.message}`);
        }
      } else if (stats.isDirectory() && recursive) {
        try {
          const dirDocs = await this.processDirectory(fullPath, true);
          documents.push(...dirDocs);
        } catch (error) {
          console.warn(`跳过目录 ${fullPath}: ${error.message}`);
        }
      }
    }

    return documents;
  }

  static isSupportedFile(fileName: string): boolean {
    const supportedExtensions = ['.txt', '.md', '.json', '.csv', '.docx', '.pdf'];
    const ext = extname(fileName).toLowerCase();
    return supportedExtensions.includes(ext);
  }

  static async getFileStats(filePath: string): Promise<{
    size: number;
    lines?: number;
    words?: number;
  }> {
    const stats = statSync(filePath);
    const ext = extname(filePath).toLowerCase();

    const result: any = {
      size: stats.size
    };

    // 对于文本文件，计算行数和词数
    if (['.txt', '.md', '.json', '.csv'].includes(ext)) {
      const content = readFileSync(filePath, 'utf-8');
      result.lines = content.split('\n').length;
      result.words = content.split(/\s+/).filter(word => word.length > 0).length;
    }

    return result;
  }
}
