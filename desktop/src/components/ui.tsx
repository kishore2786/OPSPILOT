import React from "react";
import { AlertCircle, CheckCircle2, Info, X, AlertTriangle } from "lucide-react";
import { useUIStore } from "../store/useAppStore";

export function StatusBadge({ value }: { value: string }) {
  const upper = (value || "").toUpperCase();
  const styles: Record<string, string> = {
    OPEN: "bg-sky-500/15 text-sky-400 border-sky-500/30",
    ASSIGNED: "bg-indigo-500/15 text-indigo-400 border-indigo-500/30",
    IN_PROGRESS: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    ON_HOLD: "bg-slate-500/15 text-slate-400 border-slate-500/30",
    RESOLVED: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    CLOSED: "bg-emerald-500/10 text-emerald-500/80 border-emerald-500/20",
    ACTIVE: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    AVAILABLE: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    HEALTHY: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    SUCCESS: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    BUSY: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    WARNING: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    ON_LEAVE: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    IN_MAINTENANCE: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    CRITICAL: "bg-rose-500/15 text-rose-400 border-rose-500/30",
    HIGH: "bg-orange-500/15 text-orange-400 border-orange-500/30",
    MEDIUM: "bg-indigo-500/15 text-indigo-400 border-indigo-500/30",
    LOW: "bg-slate-500/15 text-slate-400 border-slate-500/30",
    FAILURE: "bg-rose-500/15 text-rose-400 border-rose-500/30",
    DENIED: "bg-rose-500/15 text-rose-400 border-rose-500/30",
    RETIRED: "bg-slate-500/15 text-slate-400 border-slate-500/30",
    INACTIVE: "bg-slate-500/15 text-slate-400 border-slate-500/30",
    STALE: "bg-slate-500/15 text-slate-400 border-slate-500/30",
  };
  const cls = styles[upper] || "bg-slate-500/15 text-slate-300 border-slate-500/30";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold tracking-wide border whitespace-nowrap ${cls}`}
    >
      {upper.replace(/_/g, " ")}
    </span>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          {title}
        </h1>
        {subtitle && (
          <p className="text-sm text-[var(--text-secondary)] mt-0.5">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  hint,
  icon,
  tone = "indigo",
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon: React.ReactNode;
  tone?: "indigo" | "emerald" | "amber" | "rose" | "sky";
}) {
  const toneBg = {
    indigo: "bg-indigo-500/12 text-indigo-400 border-indigo-500/20",
    emerald: "bg-emerald-500/12 text-emerald-400 border-emerald-500/20",
    amber: "bg-amber-500/12 text-amber-400 border-amber-500/20",
    rose: "bg-rose-500/12 text-rose-400 border-rose-500/20",
    sky: "bg-sky-500/12 text-sky-400 border-sky-500/20",
  }[tone];

  return (
    <div className="surface-card rounded-xl p-4 transition hover:border-[var(--border-strong)]">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
            {label}
          </p>
          <p className="text-2xl font-semibold mt-1.5 tabular-nums text-[var(--text-primary)]">
            {value}
          </p>
          {hint && <p className="text-xs text-[var(--text-secondary)] mt-1">{hint}</p>}
        </div>
        <div className={`w-9 h-9 rounded-lg border flex items-center justify-center shrink-0 ${toneBg}`}>
          {icon}
        </div>
      </div>
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
  wide = false,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
    >
      <div
        className={`surface-card rounded-2xl shadow-2xl w-full ${wide ? "max-w-3xl" : "max-w-xl"} max-h-[88vh] flex flex-col animate-fade-in`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-[var(--border-subtle)]">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 px-4">
      <div className="w-12 h-12 rounded-xl surface-elevated flex items-center justify-center text-[var(--text-muted)] mb-3">
        {icon}
      </div>
      <h3 className="text-sm font-semibold text-[var(--text-primary)]">{title}</h3>
      <p className="text-xs text-[var(--text-secondary)] mt-1 max-w-sm">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-11 rounded-lg bg-[var(--bg-elevated)]" />
      ))}
    </div>
  );
}

export function ToastViewport() {
  const { toasts, removeToast } = useUIStore();
  if (toasts.length === 0) return null;
  const icons = {
    success: <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />,
    error: <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />,
    warning: <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />,
    info: <Info className="w-4 h-4 text-sky-400 shrink-0" />,
  };
  return (
    <div className="fixed bottom-4 right-4 z-[60] flex flex-col gap-2 w-80 max-w-[92vw]">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="surface-card rounded-xl shadow-xl p-3.5 flex items-start gap-2.5 animate-fade-in border border-[var(--border-strong)]"
        >
          {icons[t.variant]}
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium text-[var(--text-primary)]">{t.title}</p>
            {t.description && (
              <p className="text-xs text-[var(--text-secondary)] mt-0.5">{t.description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={() => removeToast(t.id)}
            className="text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal open={open} title={title} onClose={onCancel}>
      <p className="text-sm text-[var(--text-secondary)] mb-5">{message}</p>
      <div className="flex justify-end gap-2">
        <button type="button" className="btn-secondary" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="button"
          className="inline-flex items-center px-3.5 py-2 rounded-lg text-sm font-medium bg-rose-600 hover:bg-rose-500 text-white cursor-pointer"
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}
