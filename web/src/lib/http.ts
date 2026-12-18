export function getStoredCredentialHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  try {
    const adminKey = localStorage.getItem('huida_admin_key');
    const widgetKey = localStorage.getItem('huida_widget_key');
    if (adminKey) headers['X-Admin-Key'] = adminKey;
    if (widgetKey) headers['X-Widget-Key'] = widgetKey;
  } catch {
    // ignore storage access errors
  }
  return headers;
}

export function getGatewayAuthHeader(): Record<string, string> {
  try {
    const token = localStorage.getItem('huida_gateway_jwt');
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}

export function hasGatewaySession(): boolean {
  try {
    return Boolean(localStorage.getItem('huida_gateway_jwt'));
  } catch {
    return false;
  }
}

export async function parseErrorDetail(response: Response): Promise<string> {
  let detail = `${response.status} ${response.statusText}`;
  try {
    const body = (await response.json()) as { message?: string; detail?: string };
    if (body.message) detail = body.message;
    else if (body.detail) detail = body.detail;
  } catch {
    // ignore JSON parse failure
  }
  return detail;
}

export async function requestJsonAt<T>(
  base: string,
  path: string,
  init?: RequestInit
): Promise<T> {
  const response = await fetch(`${base}${path}`, {
    ...init,
    headers: {
      ...getStoredCredentialHeaders(),
      ...getGatewayAuthHeader(),
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });

  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }
  return response.json() as Promise<T>;
}
