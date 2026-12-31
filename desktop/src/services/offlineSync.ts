import { create } from "zustand";

export interface QueuedMutation {
  idempotency_key: string;
  operation: "CREATE_TICKET" | "UPDATE_TICKET_STATUS" | "UPDATE_EMPLOYEE";
  entity_id?: string;
  expected_version?: number;
  payload: Record<string, unknown>;
  created_at: string;
  retries: number;
  last_error?: string;
}

export interface SyncConflict {
  idempotency_key: string;
  operation: string;
  entity_id?: string;
  server_version?: number;
  client_version?: number;
  detected_at: string;
}

const CACHE_PREFIX = "opspilot.cache.v1:";
const QUEUE_KEY = "opspilot.sync.queue.v1";

export function cacheSet<T>(key: string, data: T): void {
  try {
    localStorage.setItem(
      `${CACHE_PREFIX}${key}`,
      JSON.stringify({ data, cached_at: new Date().toISOString() })
    );
  } catch {
    // quota exceeded safe ignore
  }
}

export function cacheGet<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(`${CACHE_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { data: T };
    return parsed.data;
  } catch {
    return null;
  }
}

function loadQueue(): QueuedMutation[] {
  try {
    const raw = localStorage.getItem(QUEUE_KEY);
    return raw ? (JSON.parse(raw) as QueuedMutation[]) : [];
  } catch {
    return [];
  }
}

function saveQueue(q: QueuedMutation[]): void {
  try {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(q));
  } catch {
    // ignore
  }
}

interface SyncStoreState {
  queue: QueuedMutation[];
  conflicts: SyncConflict[];
  isSyncing: boolean;
  lastSyncedAt: string | null;
  enqueue: (op: Omit<QueuedMutation, "idempotency_key" | "created_at" | "retries">) => QueuedMutation;
  setQueue: (q: QueuedMutation[]) => void;
  addConflict: (c: SyncConflict) => void;
  dismissConflict: (key: string) => void;
  setSyncing: (v: boolean) => void;
  setLastSyncedAt: (ts: string) => void;
  clearQueue: () => void;
}

export const useSyncStore = create<SyncStoreState>((set, get) => ({
  queue: loadQueue(),
  conflicts: [],
  isSyncing: false,
  lastSyncedAt: null,
  enqueue: (op) => {
    const item: QueuedMutation = {
      ...op,
      idempotency_key:
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `sync-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`,
      created_at: new Date().toISOString(),
      retries: 0,
    };
    const next = [...get().queue, item];
    saveQueue(next);
    set({ queue: next });
    return item;
  },
  setQueue: (queue) => {
    saveQueue(queue);
    set({ queue });
  },
  addConflict: (c) => set((s) => ({ conflicts: [...s.conflicts, c] })),
  dismissConflict: (key) =>
    set((s) => ({ conflicts: s.conflicts.filter((c) => c.idempotency_key !== key) })),
  setSyncing: (isSyncing) => set({ isSyncing }),
  setLastSyncedAt: (lastSyncedAt) => set({ lastSyncedAt }),
  clearQueue: () => {
    saveQueue([]);
    set({ queue: [] });
  },
}));
