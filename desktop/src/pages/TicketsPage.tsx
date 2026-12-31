import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  MessageSquare,
  Paperclip,
  Plus,
  Search,
  Send,
  Ticket as TicketIcon,
  UserCheck,
} from "lucide-react";
import { API_BASE, apiRequest } from "../services/api";
import { useSyncStore } from "../services/offlineSync";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import {
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  StatusBadge,
} from "../components/ui";
import type {
  Asset,
  Employee,
  Paginated,
  Technician,
  Ticket,
  TicketDetail,
} from "../types";

const TICKET_STATUSES = [
  "OPEN",
  "ASSIGNED",
  "IN_PROGRESS",
  "ON_HOLD",
  "RESOLVED",
  "CLOSED",
] as const;

export function TicketsPage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { accessToken, hasPermission } = useAuthStore();
  const { enqueue } = useSyncStore();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [commentBody, setCommentBody] = useState("");
  const [commentInternal, setCommentInternal] = useState(false);

  const [form, setForm] = useState({
    title: "",
    description: "",
    category: "Hardware",
    priority: "MEDIUM",
    requester_employee_id: "",
    assigned_technician_id: "",
    asset_id: "",
  });

  const params = new URLSearchParams({ page: "1", page_size: "50" });
  if (search) params.set("search", search);
  if (statusFilter) params.set("status", statusFilter);
  if (priorityFilter) params.set("priority", priorityFilter);

  const { data, isLoading } = useQuery({
    queryKey: ["tickets", search, statusFilter, priorityFilter],
    queryFn: () =>
      apiRequest<Paginated<Ticket>>(`/api/v1/tickets?${params.toString()}`, {
        cacheKey: "tickets_list",
      }),
  });

  const { data: technicians = [] } = useQuery({
    queryKey: ["technicians"],
    queryFn: () => apiRequest<Technician[]>("/api/v1/technicians", { cacheKey: "technicians" }),
  });

  const { data: employees } = useQuery({
    queryKey: ["employees_mini"],
    queryFn: () =>
      apiRequest<Paginated<Employee>>("/api/v1/employees?page_size=100", {
        cacheKey: "employees_list",
      }),
  });

  const { data: assets } = useQuery({
    queryKey: ["assets_mini"],
    queryFn: () =>
      apiRequest<Paginated<Asset>>("/api/v1/assets?page_size=100", {
        cacheKey: "assets_list",
      }),
  });

  const { data: detail, refetch: refetchDetail } = useQuery({
    queryKey: ["ticket_detail", selectedId],
    queryFn: () => apiRequest<TicketDetail>(`/api/v1/tickets/${selectedId}`),
    enabled: !!selectedId,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        title: form.title,
        description: form.description,
        category: form.category,
        priority: form.priority,
        requester_employee_id: form.requester_employee_id || null,
        assigned_technician_id: form.assigned_technician_id || null,
        asset_id: form.asset_id || null,
      };
      try {
        return await apiRequest<Ticket>("/api/v1/tickets", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      } catch (err) {
        if ((err as { status?: number }).status === 0) {
          enqueue({ operation: "CREATE_TICKET", payload });
          pushToast({
            title: "Queued Offline",
            description: "Ticket saved locally and will sync when back online.",
            variant: "warning",
          });
          return null;
        }
        throw err;
      }
    },
    onSuccess: (created) => {
      if (created) {
        pushToast({ title: `Created ${created.ticket_number}`, variant: "success" });
      }
      setCreateOpen(false);
      setForm({
        title: "",
        description: "",
        category: "Hardware",
        priority: "MEDIUM",
        requester_employee_id: "",
        assigned_technician_id: "",
        asset_id: "",
      });
      qc.invalidateQueries({ queryKey: ["tickets"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) =>
      pushToast({ title: "Create failed", description: (e as Error).message, variant: "error" }),
  });

  const updateStatus = async (ticket: Ticket, status: string) => {
    try {
      await apiRequest(`/api/v1/tickets/${ticket.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, expected_version: ticket.version }),
      });
      pushToast({ title: `${ticket.ticket_number} -> ${status}`, variant: "success" });
      qc.invalidateQueries({ queryKey: ["tickets"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      refetchDetail();
    } catch (e) {
      pushToast({ title: "Update failed", description: (e as Error).message, variant: "error" });
    }
  };

  const assignTech = async (ticketId: string, technician_id: string) => {
    try {
      await apiRequest(`/api/v1/tickets/${ticketId}/assign`, {
        method: "POST",
        body: JSON.stringify({ technician_id }),
      });
      pushToast({ title: "Technician assigned", variant: "success" });
      qc.invalidateQueries({ queryKey: ["tickets"] });
      qc.invalidateQueries({ queryKey: ["technicians"] });
      refetchDetail();
    } catch (e) {
      pushToast({ title: "Assignment failed", description: (e as Error).message, variant: "error" });
    }
  };

  const submitComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId || !commentBody.trim()) return;
    try {
      await apiRequest(`/api/v1/tickets/${selectedId}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentBody, is_internal: commentInternal }),
      });
      setCommentBody("");
      refetchDetail();
    } catch (err) {
      pushToast({ title: "Comment failed", description: (err as Error).message, variant: "error" });
    }
  };

  const uploadFile = async (file: File) => {
    if (!selectedId) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await fetch(`${API_BASE}/api/v1/tickets/${selectedId}/attachments`, {
        method: "POST",
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Upload failed");
      }
      pushToast({ title: "Attachment uploaded", variant: "success" });
      refetchDetail();
    } catch (err) {
      pushToast({ title: "Upload failed", description: (err as Error).message, variant: "error" });
    }
  };

  return (
    <div>
      <PageHeader
        title="Support Tickets"
        subtitle="Track incidents, service requests, SLA targets, technician assignments, and attachments."
        actions={
          hasPermission("tickets:write") && (
            <button type="button" onClick={() => setCreateOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" />
              New Ticket
            </button>
          )
        }
      />

      {/* Filter Bar */}
      <div className="surface-card rounded-xl p-3.5 mb-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ticket number, title, category..."
            className="input-field pl-9"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="input-field w-auto min-w-[140px]"
        >
          <option value="">All Statuses</option>
          {TICKET_STATUSES.map((s) => (
            <option key={s} value={s}>
              {s.replace(/_/g, " ")}
            </option>
          ))}
        </select>
        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="input-field w-auto min-w-[130px]"
        >
          <option value="">All Priorities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      </div>

      {/* Table */}
      <div className="surface-card rounded-xl overflow-hidden">
        {isLoading ? (
          <div className="p-5">
            <LoadingSkeleton rows={6} />
          </div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No tickets match your filters"
            description="Create a new support ticket or clear active search filters."
            icon={<TicketIcon className="w-5 h-5" />}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-medium">Ticket</th>
                  <th className="px-4 py-3 font-medium">Subject</th>
                  <th className="px-4 py-3 font-medium">Category</th>
                  <th className="px-4 py-3 font-medium">Priority</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Technician</th>
                  <th className="px-4 py-3 font-medium">SLA</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {data.items.map((t) => (
                  <tr
                    key={t.id}
                    onClick={() => setSelectedId(t.id)}
                    className="hover:bg-[var(--bg-hover)] cursor-pointer transition"
                  >
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-400 whitespace-nowrap">
                      {t.ticket_number}
                    </td>
                    <td className="px-4 py-3 font-medium text-[var(--text-primary)] max-w-xs truncate">
                      {t.title}
                    </td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">{t.category}</td>
                    <td className="px-4 py-3">
                      <StatusBadge value={t.priority} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={t.status} />
                    </td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">
                      {t.assigned_technician_name || "Unassigned"}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {t.sla_breached ? (
                        <span className="text-rose-400 font-semibold">Breached</span>
                      ) : (
                        <span className="text-emerald-400">On track</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Ticket Modal */}
      <Modal open={createOpen} title="Create Support Ticket" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Title</label>
            <input
              required
              minLength={3}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Brief summary of the issue"
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Description</label>
            <textarea
              required
              minLength={5}
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Include steps to reproduce, impact, and error details..."
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Category</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="input-field"
              >
                {["Hardware", "Software", "Network", "Access", "Security", "Infrastructure", "General"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Priority</label>
              <select
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: e.target.value })}
                className="input-field"
              >
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Requester</label>
              <select
                value={form.requester_employee_id}
                onChange={(e) => setForm({ ...form, requester_employee_id: e.target.value })}
                className="input-field"
              >
                <option value="">Select employee...</option>
                {employees?.items.map((emp) => (
                  <option key={emp.id} value={emp.id}>{emp.full_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Related Asset</label>
              <select
                value={form.asset_id}
                onChange={(e) => setForm({ ...form, asset_id: e.target.value })}
                className="input-field"
              >
                <option value="">Optional asset...</option>
                {assets?.items.map((a) => (
                  <option key={a.id} value={a.id}>{a.asset_tag} — {a.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Assign Technician</label>
            <select
              value={form.assigned_technician_id}
              onChange={(e) => setForm({ ...form, assigned_technician_id: e.target.value })}
              className="input-field"
            >
              <option value="">Unassigned</option>
              {technicians.map((tech) => (
                <option key={tech.id} value={tech.id}>
                  {tech.full_name} ({tech.tier} · {tech.active_tickets} active)
                </option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={createMutation.isPending} className="btn-primary">
              {createMutation.isPending ? "Creating..." : "Create Ticket"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Ticket Detail Modal */}
      <Modal
        open={!!selectedId}
        title={detail ? `${detail.ticket_number} — ${detail.title}` : "Ticket Details"}
        onClose={() => setSelectedId(null)}
        wide
      >
        {!detail ? (
          <LoadingSkeleton rows={4} />
        ) : (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge value={detail.priority} />
              <StatusBadge value={detail.status} />
              <span className="text-xs text-[var(--text-muted)]">v{detail.version}</span>
              {detail.asset_tag && (
                <span className="text-xs px-2 py-0.5 rounded bg-[var(--bg-elevated)] font-mono">
                  {detail.asset_tag}
                </span>
              )}
              {detail.sla_breached && (
                <span className="text-xs text-rose-400 font-semibold">SLA Breached</span>
              )}
            </div>

            <p className="text-sm text-[var(--text-secondary)] whitespace-pre-wrap surface-elevated rounded-xl p-3.5">
              {detail.description}
            </p>

            {/* Controls */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)] mb-1">
                  Update Status
                </label>
                <select
                  value={detail.status}
                  onChange={(e) => updateStatus(detail, e.target.value)}
                  className="input-field"
                  disabled={!hasPermission("tickets:write")}
                >
                  {TICKET_STATUSES.map((s) => (
                    <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)] mb-1">
                  <span className="inline-flex items-center gap-1">
                    <UserCheck className="w-3 h-3" /> Assigned Technician
                  </span>
                </label>
                <select
                  value={detail.assigned_technician_id || ""}
                  onChange={(e) => e.target.value && assignTech(detail.id, e.target.value)}
                  className="input-field"
                  disabled={!hasPermission("tickets:assign")}
                >
                  <option value="">Unassigned</option>
                  {technicians.map((tech) => (
                    <option key={tech.id} value={tech.id}>
                      {tech.full_name} ({tech.tier})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Attachments */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] flex items-center gap-1.5">
                  <Paperclip className="w-3.5 h-3.5" /> Attachments ({detail.attachments.length})
                </h4>
                {hasPermission("tickets:write") && (
                  <label className="btn-secondary text-xs py-1 px-2.5 cursor-pointer">
                    Upload file
                    <input
                      type="file"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) uploadFile(f);
                        e.target.value = "";
                      }}
                    />
                  </label>
                )}
              </div>
              {detail.attachments.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {detail.attachments.map((att) => (
                    <span
                      key={att.id}
                      className="text-xs surface-elevated rounded-lg px-2.5 py-1.5 text-[var(--text-secondary)]"
                    >
                      {att.original_filename} ({Math.ceil(att.size_bytes / 1024)} KB)
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Comments */}
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] flex items-center gap-1.5 mb-2">
                <MessageSquare className="w-3.5 h-3.5" /> Comments ({detail.comments.length})
              </h4>
              <div className="space-y-2 mb-3 max-h-44 overflow-y-auto">
                {detail.comments.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">No comments yet.</p>
                ) : (
                  detail.comments.map((c) => (
                    <div key={c.id} className="surface-elevated rounded-lg p-2.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {c.author_name}
                          {c.is_internal && (
                            <span className="ml-2 text-[10px] text-amber-400">INTERNAL</span>
                          )}
                        </span>
                        <span className="text-[10px] text-[var(--text-muted)]">
                          {new Date(c.created_at).toLocaleString()}
                        </span>
                      </div>
                      <p className="text-[var(--text-secondary)] mt-1">{c.body}</p>
                    </div>
                  ))
                )}
              </div>
              {hasPermission("tickets:write") && (
                <form onSubmit={submitComment} className="flex items-center gap-2">
                  <input
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    placeholder="Add a comment or resolution update..."
                    className="input-field flex-1"
                  />
                  <label className="text-[11px] text-[var(--text-secondary)] inline-flex items-center gap-1 whitespace-nowrap cursor-pointer">
                    <input
                      type="checkbox"
                      checked={commentInternal}
                      onChange={(e) => setCommentInternal(e.target.checked)}
                    />
                    Internal
                  </label>
                  <button type="submit" className="btn-primary py-2 px-3">
                    <Send className="w-3.5 h-3.5" />
                  </button>
                </form>
              )}
            </div>

            {/* Status History */}
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                Status Timeline
              </h4>
              <div className="space-y-1.5 max-h-36 overflow-y-auto">
                {detail.history.map((h) => (
                  <div key={h.id} className="text-[11px] text-[var(--text-secondary)] flex items-center justify-between gap-2">
                    <span>
                      <strong>{h.to_status}</strong> {h.note ? `— ${h.note}` : ""} ({h.changed_by_name})
                    </span>
                    <span className="text-[var(--text-muted)] whitespace-nowrap">
                      {new Date(h.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
