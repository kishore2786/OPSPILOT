import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AppWindow,
  Bell,
  ChevronLeft,
  ChevronRight,
  FileBarChart2,
  HardDrive,
  LayoutDashboard,
  LogOut,
  Moon,
  RefreshCw,
  ScrollText,
  Settings,
  Sun,
  Ticket,
  Users,
  Wifi,
  WifiOff,
  Wrench,
  Zap,
} from "lucide-react";
import { API_BASE, apiRequest, flushSyncQueue } from "../services/api";
import { useSyncStore } from "../services/offlineSync";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import type { NavSection, NotificationItem } from "../types";

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ReactNode }> = [
  { id: "overview", label: "Overview", icon: <LayoutDashboard className="w-4 h-4" /> },
  { id: "tickets", label: "Tickets", icon: <Ticket className="w-4 h-4" /> },
  { id: "employees", label: "Employees", icon: <Users className="w-4 h-4" /> },
  { id: "assets", label: "Assets", icon: <HardDrive className="w-4 h-4" /> },
  { id: "technicians", label: "Technicians", icon: <Wrench className="w-4 h-4" /> },
  { id: "software", label: "Software", icon: <AppWindow className="w-4 h-4" /> },
  { id: "monitoring", label: "Monitoring", icon: <Activity className="w-4 h-4" /> },
  { id: "reports", label: "Reports", icon: <FileBarChart2 className="w-4 h-4" /> },
  { id: "audit", label: "Audit Logs", icon: <ScrollText className="w-4 h-4" /> },
  { id: "settings", label: "Settings", icon: <Settings className="w-4 h-4" /> },
];

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, accessToken, refreshToken, clearSession } = useAuthStore();
  const {
    activeSection,
    sidebarCollapsed,
    theme,
    isOnline,
    wsConnected,
    setActiveSection,
    toggleSidebar,
    setTheme,
    setOnline,
    setWsConnected,
    pushToast,
  } = useUIStore();
  const { queue, isSyncing } = useSyncStore();
  const queryClient = useQueryClient();
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifications = [], refetch: refetchNotifs } = useQuery({
    queryKey: ["notifications"],
    queryFn: () =>
      apiRequest<NotificationItem[]>("/api/v1/notifications?limit=30", {
        cacheKey: "notifications",
      }),
    refetchInterval: 30000,
    enabled: !!accessToken,
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  // Online / Offline listener + auto sync replay
  useEffect(() => {
    const onOnline = async () => {
      setOnline(true);
      const res = await flushSyncQueue();
      if (res.applied > 0 || res.conflicts > 0) {
        pushToast({
          title: "Offline Queue Synchronized",
          description: `${res.applied} applied, ${res.conflicts} conflicts detected.`,
          variant: res.conflicts > 0 ? "warning" : "success",
        });
        queryClient.invalidateQueries();
      }
    };
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [setOnline, pushToast, queryClient]);

  // WebSocket live event stream
  useEffect(() => {
    if (!accessToken) return;
    const wsUrl = `${API_BASE.replace(/^http/, "ws")}/ws/events?token=${encodeURIComponent(accessToken)}`;
    let socket: WebSocket | null = null;
    let alive = true;
    try {
      socket = new WebSocket(wsUrl);
      socket.onopen = () => {
        if (alive) setWsConnected(true);
      };
      socket.onclose = () => {
        if (alive) setWsConnected(false);
      };
      socket.onerror = () => {
        if (alive) setWsConnected(false);
      };
      socket.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.event === "notification.created") {
            refetchNotifs();
            pushToast({
              title: msg.data?.title || "New Alert",
              description: msg.data?.message,
              variant: msg.data?.severity === "CRITICAL" ? "error" : "info",
            });
          } else if (msg.event === "ticket.updated") {
            queryClient.invalidateQueries({ queryKey: ["tickets"] });
            queryClient.invalidateQueries({ queryKey: ["dashboard"] });
          } else if (msg.event === "monitoring.heartbeat") {
            queryClient.invalidateQueries({ queryKey: ["monitoring"] });
          }
        } catch {
          // ignore non-json pong
        }
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      alive = false;
      socket?.close();
    };
  }, [accessToken, setWsConnected, refetchNotifs, pushToast, queryClient]);

  const handleLogout = async () => {
    try {
      await apiRequest("/api/v1/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      // ignore network error on logout
    }
    clearSession();
  };

  const handleMarkAllRead = async () => {
    try {
      await apiRequest("/api/v1/notifications/mark-all-read", { method: "POST" });
      refetchNotifs();
    } catch {
      pushToast({ title: "Failed to mark notifications", variant: "error" });
    }
  };

  const handleManualSync = async () => {
    const res = await flushSyncQueue();
    pushToast({
      title: "Sync Complete",
      description: `${res.applied} applied, ${res.conflicts} conflicts, ${res.failed} failed.`,
      variant: res.conflicts > 0 || res.failed > 0 ? "warning" : "success",
    });
    queryClient.invalidateQueries();
  };

  const activeLabel = NAV_ITEMS.find((i) => i.id === activeSection)?.label || "Overview";

  return (
    <div className="h-screen w-screen flex overflow-hidden bg-[var(--bg-app)]">
      {/* Sidebar */}
      <aside
        className={`${
          sidebarCollapsed ? "w-[70px]" : "w-[238px]"
        } shrink-0 flex flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] transition-all duration-150`}
      >
        <div className="h-14 px-3.5 flex items-center justify-between border-b border-[var(--border-subtle)]">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shrink-0">
              <Zap className="w-4 h-4 text-white" />
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <p className="text-sm font-bold tracking-tight truncate text-[var(--text-primary)]">
                  OPSPILOT
                </p>
                <p className="text-[10px] text-[var(--text-muted)] truncate">
                  {user?.organization_name || "Enterprise"}
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
            className="p-1 rounded-md text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] cursor-pointer"
          >
            {sidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveSection(item.id)}
                title={sidebarCollapsed ? item.label : undefined}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] font-medium transition cursor-pointer ${
                  active
                    ? "bg-indigo-500/15 text-indigo-400 border border-indigo-500/25"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] border border-transparent"
                }`}
              >
                <span className="shrink-0">{item.icon}</span>
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        <div className="p-2.5 border-t border-[var(--border-subtle)]">
          <div className={`flex items-center gap-2.5 px-2 py-1.5 ${sidebarCollapsed ? "justify-center" : ""}`}>
            <div className="w-8 h-8 rounded-full bg-indigo-500/20 text-indigo-300 text-xs font-semibold flex items-center justify-center shrink-0">
              {(user?.full_name || "U").slice(0, 2).toUpperCase()}
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold truncate text-[var(--text-primary)]">
                  {user?.full_name}
                </p>
                <p className="text-[10px] text-[var(--text-muted)] truncate">
                  {user?.roles?.join(", ")}
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className={`mt-1.5 w-full flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs text-[var(--text-secondary)] hover:text-rose-400 hover:bg-rose-500/10 transition cursor-pointer ${
              sidebarCollapsed ? "justify-center" : ""
            }`}
          >
            <LogOut className="w-3.5 h-3.5" />
            {!sidebarCollapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Header */}
        <header className="h-14 shrink-0 px-5 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="text-xs font-medium text-[var(--text-muted)]">OPSPILOT</span>
            <span className="text-xs text-[var(--text-muted)]">/</span>
            <span className="text-sm font-semibold text-[var(--text-primary)] truncate">
              {activeLabel}
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Sync Queue Button */}
            {queue.length > 0 && (
              <button
                type="button"
                onClick={handleManualSync}
                disabled={isSyncing}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-amber-500/15 text-amber-400 border border-amber-500/30 cursor-pointer"
              >
                <RefreshCw className={`w-3 h-3 ${isSyncing ? "animate-spin" : ""}`} />
                {queue.length} queued
              </button>
            )}

            {/* Connectivity pill */}
            <div
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border ${
                isOnline
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25"
                  : "bg-rose-500/10 text-rose-400 border-rose-500/25"
              }`}
            >
              {isOnline ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
              {isOnline ? (wsConnected ? "Live" : "Online") : "Offline Cache"}
            </div>

            {/* Theme toggle */}
            <button
              type="button"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              aria-label="Toggle theme"
              className="p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {/* Notifications Drawer Trigger */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((v) => !v)}
                aria-label="Notifications"
                className="relative p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 min-w-[15px] h-[15px] px-1 rounded-full bg-rose-500 text-white text-[9px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 surface-card rounded-2xl shadow-2xl border border-[var(--border-strong)] z-50 overflow-hidden animate-fade-in">
                  <div className="px-4 py-3 border-b border-[var(--border-subtle)] flex items-center justify-between">
                    <span className="text-sm font-semibold">Notifications</span>
                    <button
                      type="button"
                      onClick={handleMarkAllRead}
                      className="text-xs text-indigo-400 hover:text-indigo-300 cursor-pointer"
                    >
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-[var(--border-subtle)]">
                    {notifications.length === 0 ? (
                      <p className="p-6 text-center text-xs text-[var(--text-muted)]">
                        No notifications yet.
                      </p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          className={`px-4 py-3 text-xs ${n.is_read ? "opacity-65" : "bg-indigo-500/5"}`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="font-semibold text-[var(--text-primary)]">{n.title}</p>
                            <span className="text-[10px] text-[var(--text-muted)] whitespace-nowrap">
                              {n.category}
                            </span>
                          </div>
                          <p className="text-[var(--text-secondary)] mt-0.5">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Scrollable Workspace */}
        <main className="flex-1 overflow-y-auto p-5 lg:p-6">
          <div className="max-w-[1440px] mx-auto animate-fade-in">{children}</div>
        </main>
      </div>
    </div>
  );
}
