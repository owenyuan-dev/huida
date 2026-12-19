import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:18001';
const ADMIN_KEY = __ENV.ADMIN_API_KEY || 'eval-admin-key-123456';

const FIXED_VUS = Number(__ENV.VUS || 0);

export const options = FIXED_VUS
  ? {
      vus: FIXED_VUS,
      duration: __ENV.DURATION || '15s',
    }
  : {
  scenarios: {
    ramp: {
      executor: 'ramping-vus',
      startVUs: 1,
      stages: [
        { duration: '15s', target: 10 },
        { duration: '15s', target: 50 },
        { duration: '15s', target: 100 },
        { duration: '10s', target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<8000'],
  },
};

export default function () {
  const payload = JSON.stringify({
    question: '公司员工考勤与法定年假制度有什么规定？',
    kb_ids: [2],
    retrieval_mode: 'hybrid',
    use_rerank: true,
    use_query_rewrite: false,
    use_semantic_cache: false,
  });
  const res = http.post(`${BASE}/api/v1/chat/stream`, payload, {
    headers: { 'Content-Type': 'application/json', 'X-Admin-Key': ADMIN_KEY, Accept: 'text/event-stream' },
    timeout: '30s',
  });
  check(res, { 'status 200': (r) => r.status === 200, 'has done event': (r) => String(r.body).includes('event: done') });
}