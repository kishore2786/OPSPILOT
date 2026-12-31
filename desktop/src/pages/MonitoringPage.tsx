import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Cpu, HardDrive, MemoryStick, ShieldCheck } from "lucide-react";
import {
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import { LoadingSkeleton, PageHeader, StatusBadge } from "../components/ui";
import type { DeviceHealth } from "../types";

export function MonitoringPage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { hasPermission } = useAuthStore();
  const [collecting, setCollecting] = useState(false);

  const { data: devices = [], isLoading } = useQuery({
    queryKey: ["monitoring"],
    queryFn: () =>
      apiRequest<DeviceHealth[]>("/api/v1/monitoring/devices", {
        cacheKey: "monitoring_devices",
      }),
    refetchInterval: 20000,
  });

  const collectLocalSnapshot = async () => {
    setCollecting(true);
    try {
      await apiRequest("/api/v1/monitoring/collect-local", { method: "POST" });
      pushToast({
        title: "Authorized local snapshot recorded",
        description: "Collected CPU, RAM, Disk, OS, and uptime only.",
        variant: "success",
      });
      qc.invalidateQueries({ queryKey: ["monitoring"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      pushToast({ title: "Snapshot failed", description: (e as Error).message, variant: "error" });
    } finally {
      setCollecting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Device Health Monitoring"
        subtitle="Explicitly authorized endpoint telemetry for proactive infrastructure reliability."
        actions={
          hasPermission("monitoring:write") && (
            <button
              type="button"
              disabled={collecting}
              onClick={collectLocalSnapshot}
              className="btn-primary"
            >
              <Activity className="w-4 h-4" />
              {collecting ? "Sampling..." : "Collect Local Snapshot"}
            </button>
          )
        }
      />

      {/* Transparency Banner */}
      <div className="surface-card rounded-xl p-3.5 mb-5 flex items-start gap-3 border-emerald-500/25 bg-emerald-500/5">
        <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
        <div className="text-xs text-[var(--text-secondary)] leading-relaxed">
          <strong className="text-emerald-400">Privacy-First, Opt-In Telemetry:</strong>{" "}
          OPSPILOT monitoring collects only CPU %, RAM %, Disk %, hostname, OS version, and uptime.
          No keylogging, credential capture, webcam/audio capture, screen recording, or covert
          employee surveillance is ever performed.
        </div>
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {devices.map((d) => (
            <div key={d.hostname} className="surface-card rounded-xl p-5 space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold font-mono text-[var(--text-primary)]">
                    {d.hostname}
                  </h3>
                  <p className="text-xs text-[var(--text-muted)]">
                    {d.operating_system} {d.os_version ? `(${d.os_version})` : ""}
                    {d.asset_tag ? ` · ${d.asset_tag}` : ""}
                  </p>
                </div>
                <StatusBadge value={d.status} />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div className="surface-elevated rounded-lg p-3">
                  <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
                    <Cpu className="w-3.5 h-3.5 text-indigo-400" /> CPU
                  </div>
                  <p className="text-lg font-semibold tabular-nums mt-1">{d.cpu_percent}%</p>
                </div>
                <div className="surface-elevated rounded-lg p-3">
                  <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
                    <MemoryStick className="w-3.5 h-3.5 text-sky-400" /> RAM
                  </div>
                  <p className="text-lg font-semibold tabular-nums mt-1">{d.ram_percent}%</p>
                  {d.ram_used_gb && d.ram_total_gb && (
                    <p className="text-[10px] text-[var(--text-muted)]">
                      {d.ram_used_gb} / {d.ram_total_gb} GB
                    </p>
                  )}
                </div>
                <div className="surface-elevated rounded-lg p-3">
                  <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
                    <HardDrive className="w-3.5 h-3.5 text-amber-400" /> Disk
                  </div>
                  <p className="text-lg font-semibold tabular-nums mt-1">{d.disk_percent}%</p>
                  {d.disk_used_gb && d.disk_total_gb && (
                    <p className="text-[10px] text-[var(--text-muted)]">
                      {d.disk_used_gb} / {d.disk_total_gb} GB
                    </p>
                  )}
                </div>
              </div>

              {d.history.length > 1 && (
                <div className="h-32">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={d.history}>
                      <XAxis dataKey="timestamp" hide />
                      <YAxis domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 10 }} width={28} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0f172a",
                          borderColor: "rgba(148,163,184,0.2)",
                          borderRadius: 8,
                          fontSize: 11,
                        }}
                      />
                      <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#6366f1" dot={false} strokeWidth={2} />
                      <Line type="monotone" dataKey="ram" name="RAM %" stroke="#38bdf8" dot={false} strokeWidth={2} />
                      <Line type="monotone" dataKey="disk" name="Disk %" stroke="#f59e0b" dot={false} strokeWidth={1.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}

              <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)] pt-2 border-t border-[var(--border-subtle)]">
                <span>Agent v{d.agent_version}</span>
                <span>Last heartbeat: {new Date(d.last_heartbeat).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
