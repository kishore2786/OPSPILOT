import { describe, expect, it, beforeEach, vi } from "vitest";

const store = new Map<string, string>();
const memoryStorage = {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => {
    store.set(k, v);
  },
  removeItem: (k: string) => {
    store.delete(k);
  },
  clear: () => {
    store.clear();
  },
  get length() {
    return store.size;
  },
  key: (idx: number) => Array.from(store.keys())[idx] ?? null,
};

vi.stubGlobal("localStorage", memoryStorage);

import { cacheGet, cacheSet, useSyncStore } from "../services/offlineSync";

describe("OPSPILOT Offline Cache & Sync Queue", () => {
  beforeEach(() => {
    memoryStorage.clear();
    useSyncStore.getState().clearQueue();
  });

  it("caches and retrieves API read payloads", () => {
    cacheSet("dashboard", { kpis: { total_assets: 12 } });
    const cached = cacheGet<{ kpis: { total_assets: number } }>("dashboard");
    expect(cached?.kpis.total_assets).toBe(12);
  });

  it("enqueues offline mutations with unique idempotency keys", () => {
    const first = useSyncStore.getState().enqueue({
      operation: "CREATE_TICKET",
      payload: { title: "Offline issue", description: "Cannot reach Wi-Fi" },
    });
    const second = useSyncStore.getState().enqueue({
      operation: "UPDATE_TICKET_STATUS",
      entity_id: "t-1",
      expected_version: 2,
      payload: { status: "RESOLVED" },
    });
    expect(first.idempotency_key).not.toBe(second.idempotency_key);
    expect(useSyncStore.getState().queue.length).toBe(2);
  });
});
