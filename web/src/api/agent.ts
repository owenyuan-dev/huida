/**
 * Huida v2 Agent 副驾驶与人工审批工作台 API 客户端
 * - 优先走 Java 网关（/gateway-api/api/gateway/*，携带 Bearer JWT，由服务端派生部门/密级头）
 * - 无网关 Token 时，Agent 流式对话支持回退开发直连（/rag-api/api/v1/agent/stream）
 */

import type { CitationItem } from './rag';
import { getGatewayAuthHeader, parseErrorDetail } from '@/lib/http';
import { consumeSse } from '@/lib/sse';
import type { components } from './openapi';

type ApiAgentStreamRequest = components['schemas']['AgentStreamRequest'];

const GATEWAY_BASE = '/gateway-api/api/gateway';
const RAG_DIRECT_BASE = '/rag-api/api/v1';

const JWT_STORAGE_KEY = 'huida_gateway_jwt';
const PROFILE_STORAGE_KEY = 'huida_gateway_profile';

export interface GatewayUserProfile {
  username: string;
  role: string;
  allowed_departments: string[];
  max_security_level: number;
  can_approve: boolean;
}

export interface GatewayLoginResponse {
  token: string;
  token_type: string;
  user: GatewayUserProfile;
}

export interface AgentChartSeriesItem {
  name: string;
  data: number[];
}

export interface AgentChartSpec {
  type?: 'bar' | 'line';
  title?: string;
  xField?: string;
  x_field?: string;
  y_field?: string;
  categories?: string[];
  series?: AgentChartSeriesItem[];
  values?: number[];
}

export interface AgentSqlResultEvent {
  sql: string;
  rows: Array<Record<string, string | number | boolean | null>>;
  chart_spec: AgentChartSpec;
  error: string;
  retries: number;
  blocked: boolean;
}

export interface AgentToolResultEvent {
  tool_name: string;
  result: Record<string, unknown>;
}

export interface AgentApprovalRequiredEvent {
  approval_id: string;
  thread_id: string;
  order_no?: string;
  amount?: number;
  reason?: string;
  policy_citation?: string;
  message?: string;
}

export interface AgentStreamCallbacks {
  onStep?: (data: { node: string; status: string; label: string; thread_id?: string }) => void;
  onIntent?: (data: { intent: string; order_no?: string; wants_refund?: boolean }) => void;
  onCitations?: (data: {
    citations: CitationItem[];
    is_refused: boolean;
    policy_citation?: string;
  }) => void;
  onSqlResult?: (data: AgentSqlResultEvent) => void;
  onToolResult?: (data: AgentToolResultEvent) => void;
  onApprovalRequired?: (data: AgentApprovalRequiredEvent) => void;
  onDelta?: (content: string) => void;
  onDone?: (data: {
    thread_id: string;
    awaiting_approval: boolean;
    approval_id?: string | null;
    latency_ms: number;
  }) => void;
  onError?: (data: { code?: string; message: string }) => void;
}

export interface AgentThreadStatusResponse {
  ok: boolean;
  thread_id: string;
  status: 'awaiting_approval' | 'completed' | 'running' | 'not_found' | 'forbidden';
  intent?: string;
  approval_id?: string | null;
  approval_decision?: 'approved' | 'rejected' | null;
  approval_reviewer?: string;
  approval_comment?: string;
  final_answer?: string;
  message?: string;
}

export interface ApprovalTaskItem {
  id: string;
  departmentCode: string;
  threadId: string;
  actionType: string;
  targetRef: string;
  amount: number | string;
  reason: string;
  policyCitation: string;
  status: 'pending' | 'approved' | 'rejected';
  requester: string;
  reviewer: string | null;
  reviewComment: string | null;
  createdAt: string;
  resolvedAt: string | null;
}

export interface ApprovalListResponse {
  items: ApprovalTaskItem[];
  count: number;
  reviewer: string;
  role: string;
}

export interface ApprovalResolveResponse {
  approval: ApprovalTaskItem;
  agent_resume: {
    ok: boolean;
    resumed?: boolean;
    degraded?: boolean;
    final_answer?: string;
    message?: string;
  };
}

export function getGatewayToken(): string {
  try {
    return localStorage.getItem(JWT_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function getStoredGatewayProfile(): GatewayUserProfile | null {
  try {
    const raw = localStorage.getItem(PROFILE_STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as GatewayUserProfile;
  } catch {
    return null;
  }
}

export function saveGatewaySession(token: string, profile: GatewayUserProfile): void {
  try {
    localStorage.setItem(JWT_STORAGE_KEY, token);
    localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile));
  } catch {
    // ignore storage errors
  }
}

export function clearGatewaySession(): void {
  try {
    localStorage.removeItem(JWT_STORAGE_KEY);
    localStorage.removeItem(PROFILE_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

function buildGatewayHeaders(): Record<string, string> {
  return { 'Content-Type': 'application/json', ...getGatewayAuthHeader() };
}

const APPROVER_ROLES = new Set(['ROLE_ADMIN', 'ROLE_OPS_MANAGER', 'ROLE_FINANCE']);

function normalizeUserProfile(raw: Record<string, unknown>): GatewayUserProfile {
  const source = (raw.user && typeof raw.user === 'object' ? (raw.user as Record<string, unknown>) : raw);
  const username = String(source.username ?? '');
  const role = String(source.role ?? '');
  const rawDepts = source.allowed_departments ?? source.allowedDepartments;
  const allowed_departments = Array.isArray(rawDepts) ? rawDepts.map(String) : ['public'];
  const rawSec = source.max_security_level ?? source.maxSecurityLevel;
  const max_security_level = typeof rawSec === 'number' ? rawSec : Number(rawSec) || 1;
  const rawCanApprove = source.can_approve ?? source.canApprove;
  const can_approve =
    typeof rawCanApprove === 'boolean' ? rawCanApprove : APPROVER_ROLES.has(role);
  return {
    username,
    role,
    allowed_departments,
    max_security_level,
    can_approve,
  };
}

function handleUnauthorized(resp: Response): void {
  if (resp.status === 401) {
    clearGatewaySession();
  }
}

export async function loginGateway(username: string, password: string): Promise<GatewayLoginResponse> {
  const resp = await fetch(`${GATEWAY_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  const raw = (await resp.json()) as Record<string, unknown>;
  const token = String(raw.token ?? '');
  const user = normalizeUserProfile(raw);
  if (!token || !user.username) {
    throw new Error('网关登录返回格式异常');
  }
  saveGatewaySession(token, user);
  return {
    token,
    token_type: String(raw.token_type ?? 'Bearer'),
    user,
  };
}

export async function fetchGatewayMe(): Promise<GatewayUserProfile> {
  const resp = await fetch(`${GATEWAY_BASE}/auth/me`, {
    headers: buildGatewayHeaders(),
  });
  if (!resp.ok) {
    handleUnauthorized(resp);
    throw new Error(await parseErrorDetail(resp));
  }
  const raw = (await resp.json()) as Record<string, unknown>;
  const profile = normalizeUserProfile(raw);
  const token = getGatewayToken();
  if (token) saveGatewaySession(token, profile);
  return profile;
}

export async function getAgentThreadStatus(threadId: string): Promise<AgentThreadStatusResponse | null> {
  const jwt = getGatewayToken();
  if (!jwt || !threadId) return null;
  const resp = await fetch(`${GATEWAY_BASE}/agent/threads/${encodeURIComponent(threadId)}`, {
    headers: { Authorization: `Bearer ${jwt}` },
  });
  if (resp.status === 404) {
    return { ok: false, thread_id: threadId, status: 'not_found' };
  }
  if (!resp.ok) {
    handleUnauthorized(resp);
    throw new Error(await parseErrorDetail(resp));
  }
  return (await resp.json()) as AgentThreadStatusResponse;
}

export async function listApprovals(
  status?: string,
  limit = 50,
  signal?: AbortSignal
): Promise<ApprovalListResponse> {
  const params = new URLSearchParams();
  if (status && status !== 'all') params.set('status', status);
  params.set('limit', String(limit));

  const resp = await fetch(`${GATEWAY_BASE}/approvals?${params.toString()}`, {
    headers: buildGatewayHeaders(),
    signal,
  });
  if (!resp.ok) {
    handleUnauthorized(resp);
    throw new Error(await parseErrorDetail(resp));
  }
  return (await resp.json()) as ApprovalListResponse;
}

export async function resolveApproval(
  approvalId: string,
  decision: 'approved' | 'rejected',
  comment: string
): Promise<ApprovalResolveResponse> {
  const resp = await fetch(`${GATEWAY_BASE}/approvals/${encodeURIComponent(approvalId)}/resolve`, {
    method: 'POST',
    headers: buildGatewayHeaders(),
    body: JSON.stringify({ decision, comment }),
  });
  if (!resp.ok) {
    handleUnauthorized(resp);
    throw new Error(await parseErrorDetail(resp));
  }
  return (await resp.json()) as ApprovalResolveResponse;
}

export async function retryResumeApproval(approvalId: string): Promise<ApprovalResolveResponse> {
  const resp = await fetch(`${GATEWAY_BASE}/approvals/${encodeURIComponent(approvalId)}/retry-resume`, {
    method: 'POST',
    headers: buildGatewayHeaders(),
  });
  if (!resp.ok) {
    handleUnauthorized(resp);
    throw new Error(await parseErrorDetail(resp));
  }
  return (await resp.json()) as ApprovalResolveResponse;
}

export type AgentStreamRequestPayload = Partial<ApiAgentStreamRequest> &
  Pick<ApiAgentStreamRequest, 'query'>;

export async function streamAgentCopilot(
  payload: AgentStreamRequestPayload,
  callbacks: AgentStreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const jwt = getGatewayToken();
  const useGateway = Boolean(jwt);
  const endpoint = useGateway ? `${GATEWAY_BASE}/agent/stream` : `${RAG_DIRECT_BASE}/agent/stream`;

  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (useGateway) {
    headers['Authorization'] = `Bearer ${jwt}`;
  } else {
    try {
      const adminKey = localStorage.getItem('huida_admin_key');
      if (adminKey) headers['X-Admin-Key'] = adminKey;
    } catch {
      // ignore
    }
  }

  const resp = await fetch(endpoint, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal,
  });

  if (!resp.ok || !resp.body) {
    if (useGateway) handleUnauthorized(resp);
    throw new Error(`智能副驾驶请求失败：${await parseErrorDetail(resp)}`);
  }

  await consumeSse(resp, ({ event, data }) => {
    try {
      const parsed = JSON.parse(data) as Record<string, unknown>;
      if (event === 'step') {
        callbacks.onStep?.(parsed as { node: string; status: string; label: string; thread_id?: string });
      } else if (event === 'intent') {
        callbacks.onIntent?.(parsed as { intent: string; order_no?: string; wants_refund?: boolean });
      } else if (event === 'citations') {
        callbacks.onCitations?.(
          parsed as { citations: CitationItem[]; is_refused: boolean; policy_citation?: string }
        );
      } else if (event === 'sql_result') {
        callbacks.onSqlResult?.(parsed as unknown as AgentSqlResultEvent);
      } else if (event === 'tool_result') {
        callbacks.onToolResult?.(parsed as unknown as AgentToolResultEvent);
      } else if (event === 'approval_required') {
        callbacks.onApprovalRequired?.(parsed as unknown as AgentApprovalRequiredEvent);
      } else if (event === 'delta') {
        callbacks.onDelta?.(String(parsed.content ?? ''));
      } else if (event === 'done') {
        callbacks.onDone?.(
          parsed as {
            thread_id: string;
            awaiting_approval: boolean;
            approval_id?: string | null;
            latency_ms: number;
          }
        );
      } else if (event === 'error') {
        callbacks.onError?.({
          code: parsed.code ? String(parsed.code) : undefined,
          message: String(parsed.message || '智能副驾驶处理异常'),
        });
      }
    } catch {
      // ignore malformed SSE chunk
    }
  });
}
