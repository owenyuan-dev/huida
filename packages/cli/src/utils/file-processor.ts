import { readdirSync, realpathSync, statSync } from 'fs';
import { extname, join } from 'path';

export const SUPPORTED_EXTENSIONS = new Set(['.pdf', '.docx', '.xlsx', '.md', '.txt']);

export class FileProcessor {
  static isSupportedFile(filePath: string): boolean {
    return SUPPORTED_EXTENSIONS.has(extname(filePath).toLowerCase());
  }

  static collectFiles(targetPaths: string[], recursive = false): string[] {
    const collected: string[] = [];
    const seenFiles = new Set<string>();
    const visitedDirs = new Set<string>();

    const walk = (current: string) => {
      let resolved: string;
      let st;
      try {
        resolved = realpathSync(current);
        st = statSync(resolved);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        console.warn(`[huida-cli] 跳过不可访问路径: ${current} (${msg})`);
        return;
      }

      if (st.isFile()) {
        if (FileProcessor.isSupportedFile(resolved) && !seenFiles.has(resolved)) {
          seenFiles.add(resolved);
          collected.push(resolved);
        }
        return;
      }

      if (st.isDirectory()) {
        if (visitedDirs.has(resolved)) {
          return;
        }
        visitedDirs.add(resolved);
        let entries: string[];
        try {
          entries = readdirSync(resolved);
        } catch (err: unknown) {
          const msg = err instanceof Error ? err.message : String(err);
          console.warn(`[huida-cli] 跳过不可读目录: ${current} (${msg})`);
          return;
        }
        for (const entry of entries) {
          const full = join(resolved, entry);
          let childStat;
          try {
            childStat = statSync(full);
          } catch {
            continue;
          }
          if (childStat.isFile()) {
            walk(full);
          } else if (childStat.isDirectory() && recursive) {
            walk(full);
          }
        }
      }
    };

    for (const p of targetPaths) {
      walk(p);
    }
    return collected;
  }
}
