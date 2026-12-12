import { CLIConfig, DocumentInput, SearchResult } from '../types/config';

export class APIClient {
  private config: CLIConfig;

  constructor(config: CLIConfig) {
    this.config = config;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = `${this.config.apiEndpoint}${endpoint}`;
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers
    };

    if (this.config.apiKey) {
      headers['Authorization'] = `Bearer ${this.config.apiKey}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers,
        signal: AbortSignal.timeout(this.config.timeout || 30000)
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      if (error.name === 'AbortError') {
        throw new Error('请求超时');
      }
      throw error;
    }
  }

  async addDocuments(documents: DocumentInput[]): Promise<{ ids: string[] }> {
    return this.request('/documents/batch', {
      method: 'POST',
      body: JSON.stringify(documents)
    });
  }

  async searchDocuments(
    query: string,
    options: {
      topK?: number;
      similarityThreshold?: number;
      languageFilter?: string[];
    } = {}
  ): Promise<{ documents: SearchResult[]; totalFound: number }> {
    const params = new URLSearchParams();
    params.append('query', query);
    if (options.topK) params.append('topK', options.topK.toString());
    if (options.similarityThreshold) {
      params.append('similarityThreshold', options.similarityThreshold.toString());
    }
    if (options.languageFilter) {
      params.append('languageFilter', options.languageFilter.join(','));
    }

    const response = await this.request(`/documents/search?${params}`);
    return {
      documents: response.documents.map((doc: any) => ({
        id: doc.id,
        content: doc.content,
        metadata: doc.metadata,
        score: doc.score
      })),
      totalFound: response.totalFound
    };
  }

  async getDocuments(ids: string[]): Promise<any[]> {
    return this.request('/documents/get', {
      method: 'POST',
      body: JSON.stringify({ ids })
    });
  }

  async removeDocuments(ids: string[]): Promise<void> {
    await this.request('/documents', {
      method: 'DELETE',
      body: JSON.stringify({ ids })
    });
  }

  async getStats(): Promise<{ documentCount: number; collectionName: string }> {
    return this.request('/documents/stats');
  }

  async clearKnowledgeBase(): Promise<void> {
    await this.request('/documents/clear', {
      method: 'DELETE'
    });
  }

  async uploadFile(filePath: string, metadata?: Record<string, any>): Promise<{ id: string }> {
    const fs = await import('fs-extra');
    const FormData = await import('form-data');
    const fetch = await import('node-fetch');

    const formData = new FormData();
    formData.append('file', fs.createReadStream(filePath));

    if (metadata) {
      formData.append('metadata', JSON.stringify(metadata));
    }

    const response = await fetch.default(`${this.config.apiEndpoint}/documents/upload`, {
      method: 'POST',
      body: formData,
      headers: {
        ...formData.getHeaders(),
        ...(this.config.apiKey && { Authorization: `Bearer ${this.config.apiKey}` })
      },
      signal: AbortSignal.timeout(this.config.timeout || 30000)
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return await response.json();
  }

  updateConfig(config: Partial<CLIConfig>): void {
    this.config = { ...this.config, ...config };
  }
}
