import assert from 'node:assert/strict';
import test from 'node:test';
import { consumeSse, parseSseMessage } from './sse.ts';

test('parseSseMessage parses event and multi-line data', () => {
  const message = parseSseMessage('event: delta\ndata: {"content":"hello"}\ndata: {"done":true}\n\n');
  assert.deepEqual(message, {
    event: 'delta',
    data: '{"content":"hello"}\n{"done":true}',
  });
});

test('parseSseMessage returns null for blocks without data', () => {
  assert.equal(parseSseMessage(': ping'), null);
  assert.equal(parseSseMessage('event: done'), null);
});

test('consumeSse handles split chunks, multibyte text and comments', async () => {
  const encoder = new TextEncoder();
  const chunks = [
    ': keep-alive\n\n',
    'event: status\ndata: {"stage":"retrieving"}\n\n',
    'event: delta\ndata: {"content":"你',
    '好"}\n\nevent: done\ndata: {"ok":true}\n\n',
  ];
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });

  const messages: Array<{ event: string; data: string }> = [];
  await consumeSse(new Response(stream), (message) => messages.push(message));

  assert.deepEqual(messages, [
    { event: 'status', data: '{"stage":"retrieving"}' },
    { event: 'delta', data: '{"content":"你好"}' },
    { event: 'done', data: '{"ok":true}' },
  ]);
});
