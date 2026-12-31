import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, KeyRound, Moon, RefreshCw, Shield, Sun } from "lucide-react";
import { apiRequest, flushSyncQueue } from "../services/api";
import { useSyncStore } from "../services/offlineSync";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import { PageHeader, StatusBadge } from "../components/ui";

export function SettingsPage() {
  const qc = useQueryClient();
  const { user, hasPermission } = useAuthStore();
  const { theme, setTheme, pushToast } = useUIStore();
  const { queue, conflicts, dismissConflict, lastSyncedAt } = useSyncStore();

  const [orgForm, setOrgForm] = useState<{ name: string; domain: string; email: string; timezone: string }>({
    name: "",
    domain: "",
    email: "",
    timezone: "UTC",
  });
  const [pwForm, setPwForm] = useState({ current_password: "", new_password: "" });

  const { data: org } = useQuery({
    queryKey: ["org_settings"],
    queryFn: async () => {
      const res = await apiRequest<{
        name: string;
        domain?: string;
        email?: string;
        timezone: string;
        database_engine: string;
        environment: string;
        version: string;
      }>("/api/v1/settings/organization");
      setOrgForm({
        name: res.name || "",
        domain: res.domain || "",
        email: res.email || "",
        timezone: res.timezone || "UTC",
      });
      return res;
    },
    enabled: hasPermission("settings:read"),
  });

  const { data: roles = [] } = useQuery({
    queryKey: ["settings_roles"],
    queryFn: () =>
      apiRequest<Array<{ id: string; name: string; display_name: string; description: string }>>(
        "/api/v1/settings/roles"
      ),
    enabled: hasPermission("settings:read"),
  });

  const { data: backups, refetch: refetchBackups } = useQuery({
    queryKey: ["settings_backups"],
    queryFn: () =>
      apiRequest<{
        engine: string;
        backups: Array<{ filename: string; size_bytes: number; created_at: string }>;
      }>("/api/v1/settings/backups"),
    enabled: hasPermission("settings:write"),
  });

  const saveOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/settings/organization", {
        method: "PATCH",
        body: JSON.stringify(orgForm),
      });
      pushToast({ title: "Organization profile updated", variant: "success" });
      qc.invalidateQueries({ queryKey: ["org_settings"] });
    } catch (err) {
      pushToast({ title: "Update failed", description: (err as Error).message, variant: "error" });
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/auth/change-password", {
        method: "POST",
        body: JSON.stringify(pwForm),
      });
      setPwForm({ current_password: "", new_password: "" });
      pushToast({
        title: "Password updated",
        description: "Please sign in again with your new password.",
        variant: "success",
      });
    } catch (err) {
      pushToast({ title: "Change failed", description: (err as Error).message, variant: "error" });
    }
  };

  const createBackup = async () => {
    try {
      const res = await apiRequest<{ filename: string }>("/api/v1/settings/backups", {
        method: "POST",
      });
      pushToast({ title: `Backup created: ${res.filename}`, variant: "success" });
      refetchBackups();
    } catch (err) {
      pushToast({ title: "Backup failed", description: (err as Error).message, variant: "error" });
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings & Administration"
        subtitle="Manage organization profile, appearance, security, roles, offline sync, and database backups."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Organization */}
        <div className="surface-card rounded-xl p-5">
          <h3 className="text-sm font-semibold mb-3">Organization Profile</h3>
          <form onSubmit={saveOrg} className="space-y-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Company Name</label>
              <input value={orgForm.name} onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })} className="input-field" disabled={!hasPermission("settings:write")} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Domain</label>
                <input value={orgForm.domain} onChange={(e) => setOrgForm({ ...orgForm, domain: e.target.value })} className="input-field" disabled={!hasPermission("settings:write")} />
              </div>
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Timezone</label>
                <input value={orgForm.timezone} onChange={(e) => setOrgForm({ ...orgForm, timezone: e.target.value })} className="input-field" disabled={!hasPermission("settings:write")} />
              </div>
            </div>
            {org && (
              <div className="text-[11px] text-[var(--text-muted)] pt-1">
                Engine: <strong>{org.database_engine}</strong> · Env: <strong>{org.environment}</strong> · v{org.version}
              </div>
            )}
            {hasPermission("settings:write") && (
              <button type="submit" className="btn-primary text-xs">Save Organization</button>
            )}
          </form>
        </div>

        {/* Appearance & Security */}
        <div className="surface-card rounded-xl p-5 space-y-5">
          <div>
            <h3 className="text-sm font-semibold mb-2">Appearance</h3>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={`btn-secondary text-xs ${theme === "dark" ? "border-indigo-500 text-indigo-400" : ""}`}
              >
                <Moon className="w-3.5 h-3.5" /> Dark Enterprise
              </button>
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={`btn-secondary text-xs ${theme === "light" ? "border-indigo-500 text-indigo-400" : ""}`}
              >
                <Sun className="w-3.5 h-3.5" /> Light Slate
              </button>
            </div>
          </div>

          <div className="pt-4 border-t border-[var(--border-subtle)]">
            <h3 className="text-sm font-semibold mb-2 flex items-center gap-1.5">
              <KeyRound className="w-4 h-4 text-indigo-400" /> Change Password ({user?.email})
            </h3>
            <form onSubmit={changePassword} className="space-y-2.5">
              <input
                type="password"
                required
                placeholder="Current password"
                value={pwForm.current_password}
                onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                className="input-field"
              />
              <input
                type="password"
                required
                minLength={8}
                placeholder="New strong password"
                value={pwForm.new_password}
                onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                className="input-field"
              />
              <button type="submit" className="btn-secondary text-xs">Update Password</button>
            </form>
          </div>
        </div>
      </div>

      {/* Offline Sync Status */}
      <div className="surface-card rounded-xl p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold">Offline Cache & Synchronization</h3>
          <button
            type="button"
            onClick={async () => {
              const res = await flushSyncQueue();
              pushToast({
                title: "Sync finished",
                description: `${res.applied} applied, ${res.conflicts} conflicts.`,
                variant: res.conflicts > 0 ? "warning" : "success",
              });
            }}
            className="btn-secondary text-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Sync Now ({queue.length} queued)
          </button>
        </div>
        <p className="text-xs text-[var(--text-secondary)]">
          Last synced: {lastSyncedAt ? new Date(lastSyncedAt).toLocaleString() : "Ready"} ·
          Optimistic concurrency prevents silent overwrites of newer server records.
        </p>
        {conflicts.length > 0 && (
          <div className="mt-3 space-y-2">
            {conflicts.map((c) => (
              <div
                key={c.idempotency_key}
                className="rounded-lg bg-amber-500/10 border border-amber-500/30 p-3 flex items-center justify-between text-xs"
              >
                <span>
                  Conflict on <strong>{c.operation}</strong>: server v{c.server_version} vs local v{c.client_version}
                </span>
                <button
                  type="button"
                  onClick={() => dismissConflict(c.idempotency_key)}
                  className="text-amber-300 hover:underline cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Roles & Database Backups */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="surface-card rounded-xl p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-1.5">
            <Shield className="w-4 h-4 text-emerald-400" /> Role-Based Access Matrix
          </h3>
          <div className="space-y-2">
            {roles.map((r) => (
              <div key={r.id} className="surface-elevated rounded-lg p-3 flex items-center justify-between gap-2 text-xs">
                <div>
                  <p className="font-semibold text-[var(--text-primary)]">{r.display_name}</p>
                  <p className="text-[11px] text-[var(--text-muted)]">{r.description}</p>
                </div>
                <StatusBadge value={r.name} />
              </div>
            ))}
          </div>
        </div>

        {hasPermission("settings:write") && (
          <div className="surface-card rounded-xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold flex items-center gap-1.5">
                <Database className="w-4 h-4 text-sky-400" /> Database Backups
              </h3>
              <button type="button" onClick={createBackup} className="btn-primary text-xs py-1.5">
                Create Backup
              </button>
            </div>
            {!backups || backups.backups.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">No backups created yet.</p>
            ) : (
              <div className="space-y-2 max-h-56 overflow-y-auto">
                {backups.backups.map((b) => (
                  <div key={b.filename} className="surface-elevated rounded-lg px-3 py-2 flex items-center justify-between text-xs">
                    <span className="font-mono truncate">{b.filename}</span>
                    <span className="text-[var(--text-muted)] whitespace-nowrap">
                      {Math.round(b.size_bytes / 1024)} KB
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
