import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Wrench } from "lucide-react";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import { LoadingSkeleton, Modal, PageHeader, StatusBadge } from "../components/ui";
import type { Technician } from "../types";

export function TechniciansPage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { hasPermission } = useAuthStore();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    specialization: "Windows & Endpoints",
    skills: "Windows 11, Networking, PowerShell",
    tier: "L2",
    max_concurrent_tickets: "10",
  });

  const { data: techs = [], isLoading } = useQuery({
    queryKey: ["technicians"],
    queryFn: () => apiRequest<Technician[]>("/api/v1/technicians", { cacheKey: "technicians" }),
  });

  const createTech = useMutation({
    mutationFn: () =>
      apiRequest<Technician>("/api/v1/technicians", {
        method: "POST",
        body: JSON.stringify({
          full_name: form.full_name,
          email: form.email,
          specialization: form.specialization,
          skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
          tier: form.tier,
          max_concurrent_tickets: Number(form.max_concurrent_tickets) || 10,
        }),
      }),
    onSuccess: (t) => {
      pushToast({ title: `Added technician ${t.full_name}`, variant: "success" });
      setOpen(false);
      setForm({
        full_name: "",
        email: "",
        specialization: "Windows & Endpoints",
        skills: "Windows 11, Networking, PowerShell",
        tier: "L2",
        max_concurrent_tickets: "10",
      });
      qc.invalidateQueries({ queryKey: ["technicians"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) =>
      pushToast({ title: "Failed", description: (e as Error).message, variant: "error" }),
  });

  const toggleAvailability = async (t: Technician, next: string) => {
    try {
      await apiRequest(`/api/v1/technicians/${t.id}`, {
        method: "PATCH",
        body: JSON.stringify({ availability_status: next }),
      });
      qc.invalidateQueries({ queryKey: ["technicians"] });
    } catch (e) {
      pushToast({ title: "Update failed", description: (e as Error).message, variant: "error" });
    }
  };

  return (
    <div>
      <PageHeader
        title="IT Technicians"
        subtitle="Track technician skills, support tiers, availability, workload capacity, and resolution speed."
        actions={
          hasPermission("technicians:write") && (
            <button type="button" onClick={() => setOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" />
              Add Technician
            </button>
          )
        }
      />

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {techs.map((t) => (
            <div key={t.id} className="surface-card rounded-xl p-5 flex flex-col gap-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center">
                    <Wrench className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                      {t.full_name}
                    </h3>
                    <p className="text-xs text-[var(--text-muted)]">{t.specialization}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[var(--bg-elevated)] text-[var(--text-secondary)]">
                    {t.tier}
                  </span>
                  <StatusBadge value={t.availability_status} />
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {t.skills.map((s) => (
                  <span
                    key={s}
                    className="text-[11px] px-2 py-0.5 rounded-md bg-[var(--bg-elevated)] text-[var(--text-secondary)] border border-[var(--border-subtle)]"
                  >
                    {s}
                  </span>
                ))}
              </div>

              <div>
                <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)] mb-1">
                  <span>Workload Capacity</span>
                  <span className="tabular-nums font-medium">
                    {t.active_tickets} / {t.max_concurrent_tickets} ({t.utilization_percent}%)
                  </span>
                </div>
                <div className="h-2 rounded-full bg-[var(--bg-elevated)] overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${Math.min(100, t.utilization_percent)}%`,
                      backgroundColor: t.utilization_percent > 80 ? "#f43f5e" : "#6366f1",
                    }}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-[var(--border-subtle)] text-xs">
                <div className="flex items-center gap-4 text-[var(--text-secondary)]">
                  <span>Resolved: <strong className="text-[var(--text-primary)]">{t.resolved_count}</strong></span>
                  <span>Avg MTTR: <strong className="text-[var(--text-primary)]">{t.avg_resolution_hours}h</strong></span>
                </div>
                {hasPermission("technicians:write") && (
                  <select
                    value={t.availability_status}
                    onChange={(e) => toggleAvailability(t, e.target.value)}
                    className="input-field w-auto text-xs py-1 px-2"
                  >
                    <option value="AVAILABLE">Available</option>
                    <option value="BUSY">Busy</option>
                    <option value="AWAY">Away</option>
                    <option value="OFFLINE">Offline</option>
                  </select>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={open} title="Add Technician" onClose={() => setOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createTech.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Full Name</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Email</label>
              <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Tier</label>
              <select value={form.tier} onChange={(e) => setForm({ ...form, tier: e.target.value })} className="input-field">
                <option value="L1">L1</option>
                <option value="L2">L2</option>
                <option value="L3">L3</option>
                <option value="LEAD">Lead</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Max Concurrent Tickets</label>
              <input type="number" min={1} max={100} value={form.max_concurrent_tickets} onChange={(e) => setForm({ ...form, max_concurrent_tickets: e.target.value })} className="input-field" />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[var(--text-secondary)] mb-1">Specialization</label>
            <input required value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })} className="input-field" />
          </div>
          <div>
            <label className="block text-xs text-[var(--text-secondary)] mb-1">Skills (comma-separated)</label>
            <input value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} className="input-field" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Add Technician</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
