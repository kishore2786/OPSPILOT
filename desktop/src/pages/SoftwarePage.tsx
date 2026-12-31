import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppWindow, KeyRound, Plus } from "lucide-react";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import { LoadingSkeleton, Modal, PageHeader, StatusBadge } from "../components/ui";
import type { SoftwareLicense, SoftwareProduct } from "../types";

export function SoftwarePage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { hasPermission } = useAuthStore();
  const [tab, setTab] = useState<"products" | "licenses">("products");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    publisher: "",
    version_label: "1.0.0",
    category: "Productivity",
    platform: "Windows",
    total_seats: "10",
  });

  const { data: products = [], isLoading } = useQuery({
    queryKey: ["software_products"],
    queryFn: () =>
      apiRequest<SoftwareProduct[]>("/api/v1/software/products", {
        cacheKey: "software_products",
      }),
  });

  const { data: licenses = [] } = useQuery({
    queryKey: ["software_licenses"],
    queryFn: () =>
      apiRequest<SoftwareLicense[]>("/api/v1/software/licenses", {
        cacheKey: "software_licenses",
      }),
  });

  const createProd = useMutation({
    mutationFn: () =>
      apiRequest<SoftwareProduct>("/api/v1/software/products", {
        method: "POST",
        body: JSON.stringify({ ...form, total_seats: Number(form.total_seats) || 0 }),
      }),
    onSuccess: (p) => {
      pushToast({ title: `Added ${p.name}`, variant: "success" });
      setOpen(false);
      setForm({
        name: "",
        publisher: "",
        version_label: "1.0.0",
        category: "Productivity",
        platform: "Windows",
        total_seats: "10",
      });
      qc.invalidateQueries({ queryKey: ["software_products"] });
    },
    onError: (e) =>
      pushToast({ title: "Failed", description: (e as Error).message, variant: "error" }),
  });

  return (
    <div>
      <PageHeader
        title="Software Inventory & Licenses"
        subtitle="Track approved software versions, seat utilization, masked license keys, and renewal windows."
        actions={
          hasPermission("software:write") && (
            <button type="button" onClick={() => setOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" />
              Register Software
            </button>
          )
        }
      />

      <div className="flex items-center gap-2 mb-4">
        <button
          type="button"
          onClick={() => setTab("products")}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
            tab === "products" ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/30" : "surface-card text-[var(--text-secondary)]"
          }`}
        >
          <span className="inline-flex items-center gap-1.5">
            <AppWindow className="w-3.5 h-3.5" /> Catalog ({products.length})
          </span>
        </button>
        <button
          type="button"
          onClick={() => setTab("licenses")}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
            tab === "licenses" ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/30" : "surface-card text-[var(--text-secondary)]"
          }`}
        >
          <span className="inline-flex items-center gap-1.5">
            <KeyRound className="w-3.5 h-3.5" /> Licenses ({licenses.length})
          </span>
        </button>
      </div>

      <div className="surface-card rounded-xl overflow-hidden">
        {isLoading ? (
          <div className="p-5"><LoadingSkeleton rows={5} /></div>
        ) : tab === "products" ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-medium">Product</th>
                  <th className="px-4 py-3 font-medium">Publisher</th>
                  <th className="px-4 py-3 font-medium">Version</th>
                  <th className="px-4 py-3 font-medium">Platform</th>
                  <th className="px-4 py-3 font-medium">Seat Usage</th>
                  <th className="px-4 py-3 font-medium">Alerts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {products.map((p) => (
                  <tr key={p.id} className="hover:bg-[var(--bg-hover)]">
                    <td className="px-4 py-3 font-semibold text-[var(--text-primary)]">{p.name}</td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">{p.publisher}</td>
                    <td className="px-4 py-3 font-mono text-indigo-400">{p.version_label}</td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">{p.platform}</td>
                    <td className="px-4 py-3 tabular-nums">
                      {p.assigned_seats} / {p.total_seats}
                    </td>
                    <td className="px-4 py-3">
                      {p.expiring_soon_count > 0 ? (
                        <StatusBadge value="WARNING" />
                      ) : (
                        <StatusBadge value="ACTIVE" />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-medium">Product</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Key (Masked)</th>
                  <th className="px-4 py-3 font-medium">Seats</th>
                  <th className="px-4 py-3 font-medium">Expiry</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {licenses.map((l) => (
                  <tr key={l.id} className="hover:bg-[var(--bg-hover)]">
                    <td className="px-4 py-3 font-semibold text-[var(--text-primary)]">{l.product_name}</td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">{l.license_type}</td>
                    <td className="px-4 py-3 font-mono text-[var(--text-secondary)]">{l.license_key_masked}</td>
                    <td className="px-4 py-3 tabular-nums">{l.seats}</td>
                    <td className="px-4 py-3 tabular-nums">{l.expiry_date || "Perpetual"}</td>
                    <td className="px-4 py-3"><StatusBadge value={l.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={open} title="Register Software Product" onClose={() => setOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createProd.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Software Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Publisher</label>
              <input required value={form.publisher} onChange={(e) => setForm({ ...form, publisher: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Version</label>
              <input required value={form.version_label} onChange={(e) => setForm({ ...form, version_label: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Platform</label>
              <input value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Total Seats</label>
              <input type="number" min={0} value={form.total_seats} onChange={(e) => setForm({ ...form, total_seats: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Register</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
