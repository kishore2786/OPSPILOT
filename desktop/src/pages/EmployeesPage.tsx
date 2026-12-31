import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Plus, Search, Trash2, Users } from "lucide-react";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import {
  ConfirmDialog,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  StatusBadge,
} from "../components/ui";
import type { Department, Employee, Paginated } from "../types";

export function EmployeesPage() {
  const qc = useQueryClient();
  const { pushToast } = useUIStore();
  const { hasPermission } = useAuthStore();

  const [tab, setTab] = useState<"employees" | "departments">("employees");
  const [search, setSearch] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [deptModalOpen, setDeptModalOpen] = useState(false);
  const [selectedEmpId, setSelectedEmpId] = useState<string | null>(null);
  const [confirmDeact, setConfirmDeact] = useState<Employee | null>(null);

  const [form, setForm] = useState({
    employee_code: "",
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    job_title: "",
    department_id: "",
    location: "",
  });

  const [deptForm, setDeptForm] = useState({
    name: "",
    code: "",
    head_name: "",
    cost_center: "",
    description: "",
  });

  const { data: departments = [] } = useQuery({
    queryKey: ["departments"],
    queryFn: () => apiRequest<Department[]>("/api/v1/departments", { cacheKey: "departments" }),
  });

  const params = new URLSearchParams({ page: "1", page_size: "50" });
  if (search) params.set("search", search);
  if (deptFilter) params.set("department_id", deptFilter);

  const { data, isLoading } = useQuery({
    queryKey: ["employees", search, deptFilter],
    queryFn: () =>
      apiRequest<Paginated<Employee>>(`/api/v1/employees?${params.toString()}`, {
        cacheKey: "employees_list",
      }),
  });

  const { data: empDetail } = useQuery({
    queryKey: ["employee_detail", selectedEmpId],
    queryFn: () =>
      apiRequest<{
        employee: Employee;
        assets: Array<{ id: string; asset_tag: string; name: string; category: string; status: string }>;
        tickets: Array<{ id: string; ticket_number: string; title: string; priority: string; status: string }>;
      }>(`/api/v1/employees/${selectedEmpId}`),
    enabled: !!selectedEmpId,
  });

  const createEmp = useMutation({
    mutationFn: () =>
      apiRequest<Employee>("/api/v1/employees", {
        method: "POST",
        body: JSON.stringify({ ...form, department_id: form.department_id || null }),
      }),
    onSuccess: (emp) => {
      pushToast({ title: `Added ${emp.full_name}`, variant: "success" });
      setCreateOpen(false);
      setForm({
        employee_code: "",
        first_name: "",
        last_name: "",
        email: "",
        phone: "",
        job_title: "",
        department_id: "",
        location: "",
      });
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["departments"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) =>
      pushToast({ title: "Failed to add employee", description: (e as Error).message, variant: "error" }),
  });

  const createDept = useMutation({
    mutationFn: () =>
      apiRequest<Department>("/api/v1/departments", {
        method: "POST",
        body: JSON.stringify(deptForm),
      }),
    onSuccess: (d) => {
      pushToast({ title: `Department ${d.name} created`, variant: "success" });
      setDeptModalOpen(false);
      setDeptForm({ name: "", code: "", head_name: "", cost_center: "", description: "" });
      qc.invalidateQueries({ queryKey: ["departments"] });
    },
    onError: (e) =>
      pushToast({ title: "Failed to create department", description: (e as Error).message, variant: "error" }),
  });

  const deactivateEmp = async () => {
    if (!confirmDeact) return;
    try {
      await apiRequest(`/api/v1/employees/${confirmDeact.id}`, { method: "DELETE" });
      pushToast({ title: `Deactivated ${confirmDeact.full_name}`, variant: "info" });
      setConfirmDeact(null);
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      pushToast({ title: "Action failed", description: (e as Error).message, variant: "error" });
    }
  };

  return (
    <div>
      <PageHeader
        title="Employees & Departments"
        subtitle="Manage directory records, departmental assignments, assigned devices, and ticket history."
        actions={
          hasPermission("employees:write") && (
            <>
              <button type="button" onClick={() => setDeptModalOpen(true)} className="btn-secondary">
                <Building2 className="w-4 h-4" />
                Add Department
              </button>
              <button type="button" onClick={() => setCreateOpen(true)} className="btn-primary">
                <Plus className="w-4 h-4" />
                Add Employee
              </button>
            </>
          )
        }
      />

      {/* Tabs */}
      <div className="flex items-center gap-2 mb-4">
        <button
          type="button"
          onClick={() => setTab("employees")}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
            tab === "employees" ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/30" : "surface-card text-[var(--text-secondary)]"
          }`}
        >
          Employees ({data?.total ?? 0})
        </button>
        <button
          type="button"
          onClick={() => setTab("departments")}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
            tab === "departments" ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/30" : "surface-card text-[var(--text-secondary)]"
          }`}
        >
          Departments ({departments.length})
        </button>
      </div>

      {tab === "employees" ? (
        <>
          <div className="surface-card rounded-xl p-3.5 mb-4 flex flex-wrap items-center gap-3">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, code, email, title..."
                className="input-field pl-9"
              />
            </div>
            <select
              value={deptFilter}
              onChange={(e) => setDeptFilter(e.target.value)}
              className="input-field w-auto min-w-[160px]"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>

          <div className="surface-card rounded-xl overflow-hidden">
            {isLoading ? (
              <div className="p-5">
                <LoadingSkeleton rows={6} />
              </div>
            ) : !data || data.items.length === 0 ? (
              <EmptyState
                title="No employees found"
                description="Add employees or clear active search filters."
                icon={<Users className="w-5 h-5" />}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] uppercase tracking-wider">
                    <tr>
                      <th className="px-4 py-3 font-medium">Code</th>
                      <th className="px-4 py-3 font-medium">Employee</th>
                      <th className="px-4 py-3 font-medium">Department</th>
                      <th className="px-4 py-3 font-medium">Location</th>
                      <th className="px-4 py-3 font-medium">Assets</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {data.items.map((emp) => (
                      <tr
                        key={emp.id}
                        onClick={() => setSelectedEmpId(emp.id)}
                        className="hover:bg-[var(--bg-hover)] cursor-pointer transition"
                      >
                        <td className="px-4 py-3 font-mono text-indigo-400">{emp.employee_code}</td>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-[var(--text-primary)]">{emp.full_name}</p>
                          <p className="text-[11px] text-[var(--text-muted)]">{emp.email}</p>
                        </td>
                        <td className="px-4 py-3 text-[var(--text-secondary)]">
                          {emp.department_name || "Unassigned"}
                        </td>
                        <td className="px-4 py-3 text-[var(--text-secondary)]">{emp.location || "-"}</td>
                        <td className="px-4 py-3 tabular-nums">{emp.assigned_assets_count}</td>
                        <td className="px-4 py-3">
                          <StatusBadge value={emp.status} />
                        </td>
                        <td
                          className="px-4 py-3 text-right"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {hasPermission("employees:write") && (
                            <button
                              type="button"
                              onClick={() => setConfirmDeact(emp)}
                              title="Deactivate employee"
                              className="p-1.5 rounded-lg text-[var(--text-muted)] hover:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {departments.map((d) => (
            <div key={d.id} className="surface-card rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-400">
                  {d.code}
                </span>
                <span className="text-xs text-[var(--text-muted)]">{d.cost_center || "No CC"}</span>
              </div>
              <h3 className="text-base font-semibold mt-2.5 text-[var(--text-primary)]">{d.name}</h3>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                {d.description || "No description provided."}
              </p>
              <div className="flex items-center justify-between mt-4 pt-3 border-t border-[var(--border-subtle)] text-xs">
                <span className="text-[var(--text-muted)]">Head: {d.head_name || "-"}</span>
                <span className="font-semibold text-[var(--text-primary)]">
                  {d.employee_count} members
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Employee Modal */}
      <Modal open={createOpen} title="Add Employee" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createEmp.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Employee Code</label>
              <input
                required
                placeholder="EMP-1020"
                value={form.employee_code}
                onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Department</label>
              <select
                value={form.department_id}
                onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                className="input-field"
              >
                <option value="">None</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">First Name</label>
              <input
                required
                value={form.first_name}
                onChange={(e) => setForm({ ...form, first_name: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Last Name</label>
              <input
                required
                value={form.last_name}
                onChange={(e) => setForm({ ...form, last_name: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[var(--text-secondary)] mb-1">Work Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Job Title</label>
              <input
                required
                value={form.job_title}
                onChange={(e) => setForm({ ...form, job_title: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Location</label>
              <input
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={createEmp.isPending} className="btn-primary">
              Create Employee
            </button>
          </div>
        </form>
      </Modal>

      {/* Create Department Modal */}
      <Modal open={deptModalOpen} title="Add Department" onClose={() => setDeptModalOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createDept.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Name</label>
              <input
                required
                value={deptForm.name}
                onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Code</label>
              <input
                required
                placeholder="SEC"
                value={deptForm.code}
                onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Department Head</label>
              <input
                value={deptForm.head_name}
                onChange={(e) => setDeptForm({ ...deptForm, head_name: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Cost Center</label>
              <input
                placeholder="CC-600"
                value={deptForm.cost_center}
                onChange={(e) => setDeptForm({ ...deptForm, cost_center: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[var(--text-secondary)] mb-1">Description</label>
            <input
              value={deptForm.description}
              onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })}
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setDeptModalOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" className="btn-primary">
              Create Department
            </button>
          </div>
        </form>
      </Modal>

      {/* Employee Profile Modal */}
      <Modal
        open={!!selectedEmpId}
        title={empDetail ? empDetail.employee.full_name : "Employee Profile"}
        onClose={() => setSelectedEmpId(null)}
        wide
      >
        {!empDetail ? (
          <LoadingSkeleton rows={3} />
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Code</p>
                <p className="font-mono font-semibold mt-0.5">{empDetail.employee.employee_code}</p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Department</p>
                <p className="font-semibold mt-0.5">{empDetail.employee.department_name || "-"}</p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Role</p>
                <p className="font-semibold mt-0.5">{empDetail.employee.job_title}</p>
              </div>
              <div className="surface-elevated rounded-lg p-3">
                <p className="text-[var(--text-muted)]">Status</p>
                <div className="mt-1"><StatusBadge value={empDetail.employee.status} /></div>
              </div>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                Assigned Assets ({empDetail.assets.length})
              </h4>
              {empDetail.assets.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No assets assigned.</p>
              ) : (
                <div className="space-y-1.5">
                  {empDetail.assets.map((a) => (
                    <div key={a.id} className="surface-elevated rounded-lg px-3 py-2 flex items-center justify-between text-xs">
                      <span><strong className="font-mono text-indigo-400">{a.asset_tag}</strong> — {a.name}</span>
                      <StatusBadge value={a.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                Ticket History ({empDetail.tickets.length})
              </h4>
              {empDetail.tickets.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No tickets filed.</p>
              ) : (
                <div className="space-y-1.5">
                  {empDetail.tickets.map((t) => (
                    <div key={t.id} className="surface-elevated rounded-lg px-3 py-2 flex items-center justify-between text-xs">
                      <span><strong className="font-mono text-indigo-400">{t.ticket_number}</strong> — {t.title}</span>
                      <StatusBadge value={t.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={!!confirmDeact}
        title="Deactivate Employee"
        message={`Soft-delete and deactivate ${confirmDeact?.full_name}? Their historical tickets and asset logs will be preserved.`}
        confirmLabel="Deactivate"
        onConfirm={deactivateEmp}
        onCancel={() => setConfirmDeact(null)}
      />
    </div>
  );
}
