export interface SseMessage {
  event: string;
  data: string;
}

export function parseSseMessage(rawBlock: string): SseMessage | null {
  const lines = rawBlock.split(/\r?\n/);
  let event = 'message';
  const dataLines: string[] = [];

  for (const line of lines) {
    if (line.startsWith('event:')) {
      event = line.slice(6).trim();
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trim());
    }
  }

  if (!dataLines.length) return null;
  return { event, data: dataLines.join('\n') };
}

export async function consumeSse(
  response: Response,
  onMessage: (message: SseMessage) => void
): Promise<void> {
  if (!response.body) {
    throw new Error('响应不支持流式读取');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const dispatchBlock = (rawBlock: string) => {
    const message = parseSseMessage(rawBlock);
    if (message) onMessage(message);
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() ?? '';
      for (const block of blocks) {
        if (block.trim()) dispatchBlock(block);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) dispatchBlock(buffer);
  } finally {
    reader.releaseLock();
  }
}
