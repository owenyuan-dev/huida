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
    http_req_duration: ['p(95)<3000'],
  },
};

export default function () {
  const payload = JSON.stringify({
    query: '售后退款制度对大额退款审批有什么要求？',
    kb_ids: [3],
    retrieval_mode: 'hybrid',
    use_rerank: true,
    use_query_rewrite: false,
    max_security_level: 2,
    top_n: 5,
  });
  const res = http.post(`${BASE}/api/v1/debug/retrieve`, payload, {
    headers: { 'Content-Type': 'application/json', 'X-Admin-Key': ADMIN_KEY },
    timeout: '30s',
  });
  check(res, { 'status 200': (r) => r.status === 200 });
}