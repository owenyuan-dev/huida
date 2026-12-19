import assert from 'node:assert/strict';
import test from 'node:test';
import { parseErrorDetail } from './http.ts';

test('parseErrorDetail prefers message over detail', async () => {
  const response = new Response(JSON.stringify({ message: 'visible message', detail: 'raw' }), {
    status: 400,
    statusText: 'Bad Request',
  });
  assert.equal(await parseErrorDetail(response), 'visible message');
});

test('parseErrorDetail falls back to HTTP status for non-JSON bodies', async () => {
  const response = new Response('not-json', { status: 502, statusText: 'Bad Gateway' });
  assert.equal(await parseErrorDetail(response), '502 Bad Gateway');
});
