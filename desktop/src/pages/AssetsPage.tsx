import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { HardDrive, Plus, Search, Wrench } from "lucide-react";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import {
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  StatusBadge,
} from "../components/ui";
import type { Asset, Employee, MaintenanceRecord, Paginated } from "../types";

export function AssetsPage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { hasPermission } = useAuthStore();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [maintTitle, setMaintTitle] = useState("");

  const [form, setForm] = useState({
    asset_tag: "",
    serial_number: "",
    name: "",
    hostname: "",
    category: "Laptop",
    manufacturer: "",
    model: "",
    operating_system: "Windows 11 Pro",
    cpu: "",
    ram_gb: "16",
    storage_gb: "512",
    purchase_cost: "",
    warranty_expiry: "",
  });

  const params = new URLSearchParams({ page: "1", page_size: "50" });
  if (search) params.set("search", search);
  if (statusFilter) params.set("status", statusFilter);
  if (categoryFilter) params.set("category", categoryFilter);

  const { data, isLoading } = useQuery({
    queryKey: ["assets", search, statusFilter, categoryFilter],
    queryFn: () =>
      apiRequest<Paginated<Asset>>(`/api/v1/assets?${params.toString()}`, {
        cacheKey: "assets_list",
      }),
  });

  const { data: employees } = useQuery({
    queryKey: ["employees_mini"],
    queryFn: () =>
      apiRequest<Paginated<Employee>>("/api/v1/employees?page_size=100", {
        cacheKey: "employees_list",
      }),
  });

  const { data: detail, refetch: refetchDetail } = useQuery({
    queryKey: ["asset_detail", selectedId],
    queryFn: () =>
      apiRequest<{
        asset: Asset;
        maintenance: MaintenanceRecord[];
        assignments: Array<{ id: string; employee_name: string; assigned_at: string; returned_at?: string | null }>;
      }>(`/api/v1/assets/${selectedId}`),
    enabled: !!selectedId,
  });

  const createAsset = useMutation({
    mutationFn: () =>
      apiRequest<Asset>("/api/v1/assets", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          ram_gb: form.ram_gb ? Number(form.ram_gb) : null,
          storage_gb: form.storage_gb ? Number(form.storage_gb) : null,
          purchase_cost: form.purchase_cost ? Number(form.purchase_cost) : null,
          warranty_expiry: form.warranty_expiry || null,
          hostname: form.hostname || null,
        }),
      }),
    onSuccess: (a) => {
      pushToast({ title: `Registered ${a.asset_tag}`, variant: "success" });
      setCreateOpen(false);
      setForm({
        asset_tag: "",
        serial_number: "",
        name: "",
        hostname: "",
        category: "Laptop",
        manufacturer: "",
        model: "",
        operating_system: "Windows 11 Pro",
        cpu: "",
        ram_gb: "16",
        storage_gb: "512",
        purchase_cost: "",
        warranty_expiry: "",
      });
      qc.invalidateQueries({ queryKey: ["assets"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) =>
      pushToast({ title: "Register failed", description: (e as Error).message, variant: "error" }),
  });

  const assignAsset = async (assetId: string, employee_id: string) => {
    try {
      await apiRequest(`/api/v1/assets/${assetId}/assign`, {
        method: "POST",
        body: JSON.stringify({ employee_id: employee_id || null }),
      });
      pushToast({ title: employee_id ? "Asset assigned" : "Asset returned to pool", variant: "success" });
      qc.invalidateQueries({ queryKey: ["assets"] });
      refetchDetail();
    } catch (e) {
      pushToast({ title: "Assignment failed", description: (e as Error).message, variant: "error" });
    }
  };

  const logMaintenance = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId || !maintTitle.trim()) return;
    try {
      await apiRequest(`/api/v1/assets/${selectedId}/maintenance`, {
        method: "POST",
        body: JSON.stringify({
          title: maintTitle,
          maintenance_type: "PREVENTIVE",
          status: "SCHEDULED",
        }),
      });
      setMaintTitle("");
      pushToast({ title: "Maintenance scheduled", variant: "success" });
      refetchDetail();
    } catch (err) {
      pushToast({ title: "Failed", description: (err as Error).message, variant: "error" });
    }
  };

  return (
    <div>
      <PageHeader
        title="Hardware Assets"
        subtitle="Track laptops, servers, networking gear, serial numbers, warranties, and maintenance."
        actions={
          hasPermission("assets:write") && (
            <button type="button" onClick={() => setCreateOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" />
              Register Asset
            </button>
          )
        }
      />

      <div className="surface-card rounded-xl p-3.5 mb-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search asset tag, serial, model, hostname..."
            className="input-field pl-9"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="input-field w-auto"
        >
          <option value="">All Categories</option>
          {["Laptop", "Desktop", "Server", "Network", "Monitor", "Printer"].map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="input-field w-auto"
        >
          <option value="">All Statuses</option>
          <option value="AVAILABLE">Available</option>
          <option value="ASSIGNED">Assigned</option>
          <option value="IN_MAINTENANCE">In Maintenance</option>
          <option value="RETIRED">Retired</option>
        </select>
      </div>

      <div className="surface-card rounded-xl overflow-hidden">
        {isLoading ? (
          <div className="p-5"><LoadingSkeleton rows={6} /></div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No hardware assets found"
            description="Register your first device or clear filters."
            icon={<HardDrive className="w-5 h-5" />}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-medium">Asset Tag</th>
                  <th className="px-4 py-3 font-medium">Device</th>
                  <th className="px-4 py-3 font-medium">Category</th>
                  <th className="px-4 py-3 font-medium">Serial #</th>
                  <th className="px-4 py-3 font-medium">Assigned To</th>
                  <th className="px-4 py-3 font-medium">Warranty</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {data.items.map((a) => (
                  <tr
                    key={a.id}
                    onClick={() => setSelectedId(a.id)}
                    className="hover:bg-[var(--bg-hover)] cursor-pointer transition"
                  >
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-400">{a.asset_tag}</td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-[var(--text-primary)]">{a.name}</p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        {a.hostname || a.manufacturer || "-"}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">{a.category}</td>
                    <td className="px-4 py-3 font-mono text-[var(--text-secondary)]">{a.serial_number}</td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">
                      {a.assigned_employee_name || "Pool"}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-[var(--text-secondary)]">
                      {a.warranty_expiry || "-"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={a.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Register Asset Modal */}
      <Modal open={createOpen} title="Register Hardware Asset" onClose={() => setCreateOpen(false)} wide>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createAsset.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Asset Tag</label>
              <input required placeholder="OPS-LPT-099" value={form.asset_tag} onChange={(e) => setForm({ ...form, asset_tag: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Serial Number</label>
              <input required placeholder="SN-XYZ-123" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Category</label>
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="input-field">
                {["Laptop", "Desktop", "Server", "Network", "Monitor", "Printer"].map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Device Name</label>
              <input required placeholder="Dell Latitude 7450" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Hostname</label>
              <input placeholder="WS-OPS-099" value={form.hostname} onChange={(e) => setForm({ ...form, hostname: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">CPU</label>
              <input placeholder="Core i7" value={form.cpu} onChange={(e) => setForm({ ...form, cpu: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">RAM (GB)</label>
              <input type="number" value={form.ram_gb} onChange={(e) => setForm({ ...form, ram_gb: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Cost ($)</label>
              <input type="number" step="0.01" value={form.purchase_cost} onChange={(e) => setForm({ ...form, purchase_cost: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Warranty Expiry</label>
              <input type="date" value={form.warranty_expiry} onChange={(e) => setForm({ ...form, warranty_expiry: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={createAsset.isPending} className="btn-primary">Register Asset</button>
          </div>
        </form>
      </Modal>

      {/* Asset Detail Modal */}
      <Modal
        open={!!selectedId}
        title={detail ? `${detail.asset.asset_tag} — ${detail.asset.name}` : "Asset Detail"}
        onClose={() => setSelectedId(null)}
        wide
      >
        {!detail ? (
          <LoadingSkeleton rows={4} />
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Serial #</p>
                <p className="font-mono font-semibold mt-0.5">{detail.asset.serial_number}</p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Specs</p>
                <p className="font-semibold mt-0.5">
                  {detail.asset.ram_gb ? `${detail.asset.ram_gb}GB RAM` : "-"} · {detail.asset.storage_gb ? `${detail.asset.storage_gb}GB` : "-"}
                </p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">OS</p>
                <p className="font-semibold mt-0.5 truncate">{detail.asset.operating_system || "-"}</p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Status</p>
                <div className="mt-1"><StatusBadge value={detail.asset.status} /></div>
              </div>
            </div>

            {hasPermission("assets:write") && (
              <div>
                <label className="block text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)] mb-1">
                  Assign Employee
                </label>
                <select
                  value={detail.asset.assigned_employee_id || ""}
                  onChange={(e) => assignAsset(detail.asset.id, e.target.value)}
                  className="input-field"
                >
                  <option value="">Unassigned (IT Pool)</option>
                  {employees?.items.map((emp) => (
                    <option key={emp.id} value={emp.id}>{emp.full_name} ({emp.employee_code})</option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] flex items-center gap-1.5 mb-2">
                <Wrench className="w-3.5 h-3.5" /> Maintenance History ({detail.maintenance.length})
              </h4>
              <div className="space-y-1.5 mb-3">
                {detail.maintenance.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">No maintenance records.</p>
                ) : (
                  detail.maintenance.map((m) => (
                    <div key={m.id} className="surface-elevated rounded-lg px-3 py-2 flex items-center justify-between text-xs">
                      <span><strong>{m.title}</strong> ({m.maintenance_type})</span>
                      <StatusBadge value={m.status} />
                    </div>
                  ))
                )}
              </div>
              {hasPermission("assets:write") && (
                <form onSubmit={logMaintenance} className="flex gap-2">
                  <input
                    value={maintTitle}
                    onChange={(e) => setMaintTitle(e.target.value)}
                    placeholder="Schedule maintenance task..."
                    className="input-field flex-1"
                  />
                  <button type="submit" className="btn-secondary">Schedule</button>
                </form>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
