import { create } from "zustand";
import type { NavSection, UserProfile } from "../types";

export interface ToastMessage {
  id: string;
  title: string;
  description?: string;
  variant: "success" | "error" | "info" | "warning";
}

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserProfile | null;
  setSession: (access: string, refresh: string, user: UserProfile) => void;
  setUser: (user: UserProfile) => void;
  clearSession: () => void;
  hasPermission: (perm: string) => boolean;
}

const STORAGE_KEY = "opspilot.session.v1";

function loadInitialSession(): {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserProfile | null;
} {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY) || localStorage.getItem(STORAGE_KEY);
    if (!raw) return { accessToken: null, refreshToken: null, user: null };
    return JSON.parse(raw);
  } catch {
    return { accessToken: null, refreshToken: null, user: null };
  }
}

const initial = loadInitialSession();

export const useAuthStore = create<AuthState>((set, get) => ({
  ...initial,
  setSession: (accessToken, refreshToken, user) => {
    const payload = { accessToken, refreshToken, user };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // ignore storage errors
    }
    set(payload);
  },
  setUser: (user) => {
    const state = get();
    const payload = {
      accessToken: state.accessToken,
      refreshToken: state.refreshToken,
      user,
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // ignore
    }
    set({ user });
  },
  clearSession: () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
    set({ accessToken: null, refreshToken: null, user: null });
  },
  hasPermission: (perm: string) => {
    const u = get().user;
    if (!u) return false;
    return u.roles.includes("ADMIN") || u.permissions.includes(perm);
  },
}));

interface UIState {
  activeSection: NavSection;
  sidebarCollapsed: boolean;
  theme: "dark" | "light";
  isOnline: boolean;
  wsConnected: boolean;
  toasts: ToastMessage[];
  setActiveSection: (s: NavSection) => void;
  toggleSidebar: () => void;
  setTheme: (t: "dark" | "light") => void;
  setOnline: (v: boolean) => void;
  setWsConnected: (v: boolean) => void;
  pushToast: (t: Omit<ToastMessage, "id">) => void;
  removeToast: (id: string) => void;
}

const THEME_KEY = "opspilot.theme";
const initialTheme = (localStorage.getItem(THEME_KEY) as "dark" | "light") || "dark";
if (typeof document !== "undefined") {
  document.documentElement.classList.toggle("dark", initialTheme === "dark");
}

export const useUIStore = create<UIState>((set) => ({
  activeSection: "overview",
  sidebarCollapsed: false,
  theme: initialTheme,
  isOnline: typeof navigator !== "undefined" ? navigator.onLine : true,
  wsConnected: false,
  toasts: [],
  setActiveSection: (activeSection) => set({ activeSection }),
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setTheme: (theme) => {
    localStorage.setItem(THEME_KEY, theme);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", theme === "dark");
    }
    set({ theme });
  },
  setOnline: (isOnline) => set({ isOnline }),
  setWsConnected: (wsConnected) => set({ wsConnected }),
  pushToast: (toast) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    set((s) => ({ toasts: [...s.toasts, { ...toast, id }] }));
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((item) => item.id !== id) }));
    }, 4200);
  },
  removeToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
