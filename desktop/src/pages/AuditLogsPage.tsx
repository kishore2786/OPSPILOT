import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ScrollText, Search } from "lucide-react";
import { apiRequest } from "../services/api";
import { EmptyState, LoadingSkeleton, PageHeader, StatusBadge } from "../components/ui";
import type { AuditLogItem, Paginated } from "../types";

export function AuditLogsPage() {
  const [search, setSearch] = useState("");
  const [outcome, setOutcome] = useState("");

  const params = new URLSearchParams({ page: "1", page_size: "50" });
  if (search) params.set("search", search);
  if (outcome) params.set("outcome", outcome);

  const { data, isLoading } = useQuery({
    queryKey: ["audit_logs", search, outcome],
    queryFn: () =>
      apiRequest<Paginated<AuditLogItem>>(`/api/v1/audit-logs?${params.toString()}`, {
        cacheKey: "audit_logs",
      }),
  });

  return (
    <div>
      <PageHeader
        title="Security & Audit Logs"
        subtitle="Immutable chronological record of authentication, ticket transitions, asset assignments, and admin actions."
      />

      <div className="surface-card rounded-xl p-3.5 mb-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by actor email, action, or resource..."
            className="input-field pl-9"
          />
        </div>
        <select
          value={outcome}
          onChange={(e) => setOutcome(e.target.value)}
          className="input-field w-auto"
        >
          <option value="">All Outcomes</option>
          <option value="SUCCESS">Success</option>
          <option value="FAILURE">Failure</option>
          <option value="DENIED">Denied</option>
        </select>
      </div>

      <div className="surface-card rounded-xl overflow-hidden">
        {isLoading ? (
          <div className="p-5"><LoadingSkeleton rows={6} /></div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No audit events found"
            description="No records matched your current filter."
            icon={<ScrollText className="w-5 h-5" />}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                  <th className="px-4 py-3 font-medium">Action</th>
                  <th className="px-4 py-3 font-medium">Actor</th>
                  <th className="px-4 py-3 font-medium">Resource</th>
                  <th className="px-4 py-3 font-medium">IP</th>
                  <th className="px-4 py-3 font-medium">Outcome</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {data.items.map((log) => (
                  <tr key={log.id} className="hover:bg-[var(--bg-hover)]">
                    <td className="px-4 py-3 tabular-nums text-[var(--text-secondary)] whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-400">
                      {log.action}
                    </td>
                    <td className="px-4 py-3 text-[var(--text-primary)]">
                      {log.actor_email || "System"}
                    </td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">
                      {log.resource_type}
                      {log.resource_id ? ` · ${log.resource_id}` : ""}
                    </td>
                    <td className="px-4 py-3 font-mono text-[var(--text-muted)]">
                      {log.ip_address || "-"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={log.outcome} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
