import { useAuthStore, useUIStore } from "../store/useAppStore";
import { cacheGet, cacheSet, useSyncStore } from "./offlineSync";

export const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function tryRefreshToken(): Promise<string | null> {
  const { refreshToken, setSession, clearSession } = useAuthStore.getState();
  if (!refreshToken) return null;
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        clearSession();
        return null;
      }
      const data = await res.json();
      setSession(data.access_token, data.refresh_token, data.user);
      return data.access_token as string;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { cacheKey?: string; skipAuth?: boolean } = {}
): Promise<T> {
  const { cacheKey, skipAuth, headers, ...rest } = options;
  const { accessToken } = useAuthStore.getState();
  const isGet = !rest.method || rest.method.toUpperCase() === "GET";

  const finalHeaders: Record<string, string> = {
    ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(headers as Record<string, string>),
  };
  if (!skipAuth && accessToken) {
    finalHeaders["Authorization"] = `Bearer ${accessToken}`;
  }

  try {
    let res = await fetch(`${API_BASE}${path}`, { ...rest, headers: finalHeaders });
    useUIStore.getState().setOnline(true);

    if (res.status === 401 && !skipAuth && path !== "/api/v1/auth/login") {
      const newToken = await tryRefreshToken();
      if (newToken) {
        finalHeaders["Authorization"] = `Bearer ${newToken}`;
        res = await fetch(`${API_BASE}${path}`, { ...rest, headers: finalHeaders });
      }
    }

    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const err = await res.json();
        msg = err.detail || msg;
      } catch {
        // ignore parse failure
      }
      throw new ApiError(msg, res.status);
    }

    if (res.status === 204) return undefined as T;
    const json = (await res.json()) as T;
    if (isGet && cacheKey) {
      cacheSet(cacheKey, json);
    }
    return json;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    useUIStore.getState().setOnline(false);
    if (isGet && cacheKey) {
      const cached = cacheGet<T>(cacheKey);
      if (cached !== null) return cached;
    }
    throw new ApiError("Network unavailable. Operating in offline mode.", 0);
  }
}

export async function downloadAuthenticatedFile(path: string, fallbackName: string): Promise<void> {
  const { accessToken } = useAuthStore.getState();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  if (!res.ok) {
    throw new ApiError(`Export failed (${res.status})`, res.status);
  }
  const blob = await res.blob();
  const cd = res.headers.get("Content-Disposition") || "";
  const match = cd.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function flushSyncQueue(): Promise<{
  applied: number;
  conflicts: number;
  failed: number;
}> {
  const store = useSyncStore.getState();
  if (store.isSyncing || store.queue.length === 0) {
    return { applied: 0, conflicts: 0, failed: 0 };
  }
  store.setSyncing(true);
  try {
    const resp = await apiRequest<{
      server_time: string;
      results: Array<{
        idempotency_key: string;
        status: string;
        server_version?: number;
        client_version?: number;
      }>;
    }>("/api/v1/sync/push", {
      method: "POST",
      body: JSON.stringify({
        operations: store.queue.map((q) => ({
          idempotency_key: q.idempotency_key,
          operation: q.operation,
          entity_id: q.entity_id,
          expected_version: q.expected_version,
          payload: q.payload,
        })),
      }),
    });

    const resultMap = new Map(resp.results.map((r) => [r.idempotency_key, r]));
    const remaining = [];
    let applied = 0;
    let conflicts = 0;
    let failed = 0;

    for (const item of store.queue) {
      const r = resultMap.get(item.idempotency_key);
      if (!r) {
        remaining.push(item);
        continue;
      }
      if (r.status === "APPLIED" || r.status === "DUPLICATE_SKIPPED") {
        applied += 1;
      } else if (r.status === "CONFLICT") {
        conflicts += 1;
        store.addConflict({
          idempotency_key: item.idempotency_key,
          operation: item.operation,
          entity_id: item.entity_id,
          server_version: r.server_version,
          client_version: r.client_version,
          detected_at: new Date().toISOString(),
        });
      } else {
        failed += 1;
      }
    }

    store.setQueue(remaining);
    store.setLastSyncedAt(resp.server_time);
    return { applied, conflicts, failed };
  } finally {
    store.setSyncing(false);
  }
}
