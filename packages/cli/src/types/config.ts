export interface CLIConfig {
  apiEndpoint: string;
  apiKey?: string;
  defaultLanguage?: string;
  defaultBatchSize?: number;
  timeout?: number;
}

export interface DocumentMetadata {
  title?: string;
  source?: string;
  author?: string;
  category?: string;
  tags?: string[];
  language?: string;
  created?: string;
}

export interface DocumentInput {
  content: string;
  metadata?: DocumentMetadata;
  id?: string;
}

export interface SearchResult {
  id: string;
  content: string;
  metadata: DocumentMetadata;
  score: number;
}
