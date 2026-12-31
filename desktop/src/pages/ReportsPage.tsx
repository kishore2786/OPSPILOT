import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, downloadAuthenticatedFile } from "../services/api";
import { useUIStore } from "../store/useAppStore";
import { LoadingSkeleton, PageHeader } from "../components/ui";

interface ReportsSummary {
  tickets_by_status: Array<{ name: string; value: number }>;
  tickets_by_category: Array<{ name: string; value: number }>;
  assets_by_category: Array<{ category: string; count: number; total_value: number }>;
  technician_performance: Array<{
    name: string;
    tier: string;
    resolved_count: number;
    avg_resolution_hours: number;
  }>;
}

const REPORT_TYPES: Array<{ id: string; title: string; desc: string }> = [
  { id: "tickets", title: "Support Tickets Report", desc: "Status, SLA compliance, priority, and assignee details." },
  { id: "employees", title: "Employee Directory Report", desc: "Departments, job titles, locations, and active status." },
  { id: "assets", title: "Hardware Assets Report", desc: "Serial numbers, valuations, assignments, and warranty expiry." },
  { id: "technicians", title: "Technician Performance", desc: "Active queue, total resolved tickets, and mean time to resolve." },
];

export function ReportsPage() {
  const { pushToast } = useUIStore();
  const { data, isLoading } = useQuery({
    queryKey: ["reports_summary"],
    queryFn: () => apiRequest<ReportsSummary>("/api/v1/reports/summary", { cacheKey: "reports_summary" }),
  });

  const handleExport = async (type: string, format: "csv" | "xlsx" | "pdf") => {
    try {
      await downloadAuthenticatedFile(
        `/api/v1/reports/export/${type}?format=${format}`,
        `opspilot_${type}.${format}`
      );
      pushToast({
        title: `Exported ${type.toUpperCase()} (${format.toUpperCase()})`,
        variant: "success",
      });
    } catch (e) {
      pushToast({ title: "Export failed", description: (e as Error).message, variant: "error" });
    }
  };

  return (
    <div>
      <PageHeader
        title="Reports & Analytics"
        subtitle="Generate executive summaries and export live data to PDF, Excel (XLSX), or CSV."
      />

      {/* Export Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-5">
        {REPORT_TYPES.map((rep) => (
          <div key={rep.id} className="surface-card rounded-xl p-4 flex flex-col justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">{rep.title}</h3>
              <p className="text-xs text-[var(--text-secondary)] mt-0.5">{rep.desc}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleExport(rep.id, "csv")}
                className="btn-secondary text-xs py-1.5 px-3"
              >
                <Download className="w-3.5 h-3.5" /> CSV
              </button>
              <button
                type="button"
                onClick={() => handleExport(rep.id, "xlsx")}
                className="btn-secondary text-xs py-1.5 px-3"
              >
                <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" /> Excel
              </button>
              <button
                type="button"
                onClick={() => handleExport(rep.id, "pdf")}
                className="btn-primary text-xs py-1.5 px-3"
              >
                <FileText className="w-3.5 h-3.5" /> PDF
              </button>
            </div>
          </div>
        ))}
      </div>

      {isLoading || !data ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="surface-card rounded-xl p-4">
            <h3 className="text-sm font-semibold mb-3">Tickets by Category</h3>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.tickets_by_category}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "rgba(148,163,184,0.2)",
                      borderRadius: 10,
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="value" name="Tickets" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="surface-card rounded-xl p-4">
            <h3 className="text-sm font-semibold mb-3">Asset Valuation by Category</h3>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.assets_by_category}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="category" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "rgba(148,163,184,0.2)",
                      borderRadius: 10,
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="total_value" name="Total Value ($)" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
