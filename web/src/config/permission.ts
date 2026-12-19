export const PERMISSIONS = {
  CHAT_VIEW: 'chat:view',
  KNOWLEDGE_VIEW: 'knowledge:view',
  DEBUG_VIEW: 'debug:view',
  EVALUATION_VIEW: 'evaluation:view',
  LEADS_VIEW: 'leads:view',
  AGENT_VIEW: 'agent:view',
  APPROVALS_VIEW: 'approvals:view',
  SYSTEM_CREDENTIALS: 'system:credentials',
} as const;

export type PermissionValue = (typeof PERMISSIONS)[keyof typeof PERMISSIONS];

export interface PermissionOption {
  value: PermissionValue;
}

const ROLE_PERMISSIONS: Record<string, PermissionValue[]> = {
  ROLE_ADMIN: Object.values(PERMISSIONS),
  ROLE_OPS_MANAGER: [
    PERMISSIONS.CHAT_VIEW,
    PERMISSIONS.KNOWLEDGE_VIEW,
    PERMISSIONS.DEBUG_VIEW,
    PERMISSIONS.EVALUATION_VIEW,
    PERMISSIONS.LEADS_VIEW,
    PERMISSIONS.AGENT_VIEW,
    PERMISSIONS.APPROVALS_VIEW,
    PERMISSIONS.SYSTEM_CREDENTIALS,
  ],
  ROLE_FINANCE: [
    PERMISSIONS.CHAT_VIEW,
    PERMISSIONS.AGENT_VIEW,
    PERMISSIONS.APPROVALS_VIEW,
  ],
  ROLE_RD: [PERMISSIONS.CHAT_VIEW, PERMISSIONS.AGENT_VIEW],
  ROLE_OPS: [PERMISSIONS.CHAT_VIEW, PERMISSIONS.AGENT_VIEW],
  ROLE_STAFF: [PERMISSIONS.CHAT_VIEW],
  ROLE_GUEST: [PERMISSIONS.CHAT_VIEW],
};

export function permissionsForRole(role?: string): PermissionOption[] {
  const values = (role && ROLE_PERMISSIONS[role]) || [PERMISSIONS.CHAT_VIEW];
  return values.map((value) => ({ value }));
}
