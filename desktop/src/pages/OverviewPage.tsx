import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  HardDrive,
  RefreshCw,
  ShieldAlert,
  Ticket,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../services/api";
import { useUIStore } from "../store/useAppStore";
import { LoadingSkeleton, MetricCard, PageHeader, StatusBadge } from "../components/ui";
import type { DashboardSummary } from "../types";

const CHART_COLORS = ["#6366f1", "#10b981", "#f59e0b", "#f43f5e", "#38bdf8"];

export function OverviewPage() {
  const { setActiveSection } = useUIStore();
  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () =>
      apiRequest<DashboardSummary>("/api/v1/dashboard/summary", {
        cacheKey: "dashboard",
      }),
    refetchInterval: 45000,
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error || !data) {
    return (
      <div className="surface-card rounded-xl p-8 text-center">
        <p className="text-sm text-rose-400">Unable to load dashboard metrics.</p>
        <button type="button" onClick={() => refetch()} className="btn-secondary mt-3">
          Retry
        </button>
      </div>
    );
  }

  const { kpis } = data;

  return (
    <div>
      <PageHeader
        title="Operations Overview"
        subtitle="Real-time IT service desk, asset lifecycle, and endpoint health summary."
        actions={
          <>
            <button
              type="button"
              onClick={() => refetch()}
              className="btn-secondary"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => setActiveSection("tickets")}
              className="btn-primary"
            >
              <Ticket className="w-3.5 h-3.5" />
              Manage Tickets
            </button>
          </>
        }
      />

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <MetricCard
          label="Employees"
          value={kpis.total_employees}
          hint="Active directory records"
          icon={<Users className="w-4 h-4" />}
          tone="sky"
        />
        <MetricCard
          label="Hardware Assets"
          value={kpis.total_assets}
          hint={`${kpis.warranties_expiring_30d} warranty expiring <30d`}
          icon={<HardDrive className="w-4 h-4" />}
          tone="indigo"
        />
        <MetricCard
          label="Open / Pending Tickets"
          value={kpis.open_tickets + kpis.pending_tickets}
          hint={`${kpis.open_tickets} open · ${kpis.pending_tickets} active`}
          icon={<Clock className="w-4 h-4" />}
          tone="amber"
        />
        <MetricCard
          label="Resolved Tickets"
          value={kpis.resolved_tickets}
          hint={`of ${kpis.total_tickets} total tickets`}
          icon={<CheckCircle2 className="w-4 h-4" />}
          tone="emerald"
        />
      </div>

      {/* Secondary Alert Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-5">
        <div className="surface-card rounded-xl px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            <span className="text-xs font-medium text-[var(--text-secondary)]">SLA Breached</span>
          </div>
          <span className="text-base font-semibold tabular-nums text-rose-400">
            {kpis.sla_breached}
          </span>
        </div>
        <div className="surface-card rounded-xl px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 text-amber-400" />
            <span className="text-xs font-medium text-[var(--text-secondary)]">
              Licenses Expiring (30d)
            </span>
          </div>
          <span className="text-base font-semibold tabular-nums text-amber-400">
            {kpis.licenses_expiring_30d}
          </span>
        </div>
        <div className="surface-card rounded-xl px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Activity className="w-4 h-4 text-emerald-400" />
            <span className="text-xs font-medium text-[var(--text-secondary)]">
              Healthy Endpoints
            </span>
          </div>
          <span className="text-base font-semibold tabular-nums text-emerald-400">
            {kpis.healthy_devices} / {kpis.monitored_devices}
          </span>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-5">
        <div className="surface-card rounded-xl p-4 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">7-Day Ticket Volume</h3>
            <span className="text-xs text-[var(--text-muted)]">Created vs. Resolved</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.ticket_trend}>
                <defs>
                  <linearGradient id="gCreated" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="gResolved" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "rgba(148,163,184,0.2)",
                    borderRadius: 10,
                    fontSize: 12,
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="created"
                  name="Created"
                  stroke="#6366f1"
                  fill="url(#gCreated)"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="resolved"
                  name="Resolved"
                  stroke="#10b981"
                  fill="url(#gResolved)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card rounded-xl p-4">
          <h3 className="text-sm font-semibold mb-3">Asset Status</h3>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.asset_status_chart}
                  dataKey="count"
                  nameKey="status"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {data.asset_status_chart.map((_, idx) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "rgba(148,163,184,0.2)",
                    borderRadius: 10,
                    fontSize: 12,
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap gap-2 mt-1">
            {data.asset_status_chart.map((entry, idx) => (
              <div key={entry.status} className="inline-flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                />
                {entry.status.replace(/_/g, " ")} ({entry.count})
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Workload & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="surface-card rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Technician Workload</h3>
            <button
              type="button"
              onClick={() => setActiveSection("technicians")}
              className="text-xs text-indigo-400 hover:text-indigo-300 cursor-pointer"
            >
              View team
            </button>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.technician_workload} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis dataKey="name" type="category" width={115} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "rgba(148,163,184,0.2)",
                    borderRadius: 10,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="active_tickets" name="Active Tickets" fill="#6366f1" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Recent Activity</h3>
            <button
              type="button"
              onClick={() => setActiveSection("audit")}
              className="text-xs text-indigo-400 hover:text-indigo-300 cursor-pointer"
            >
              Audit logs
            </button>
          </div>
          <div className="divide-y divide-[var(--border-subtle)] max-h-56 overflow-y-auto">
            {data.recent_activity.map((item) => (
              <div key={item.id} className="py-2.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-medium text-[var(--text-primary)] truncate">
                    {item.action.replace(/_/g, " ")}
                    {item.resource_id ? ` · ${item.resource_id}` : ""}
                  </p>
                  <p className="text-[11px] text-[var(--text-muted)] truncate">
                    {item.actor} · {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>
                <StatusBadge value={item.outcome} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
