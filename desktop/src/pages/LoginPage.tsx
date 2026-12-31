import React, { useState } from "react";
import { Eye, EyeOff, KeyRound, Lock, Mail, ShieldCheck, Zap } from "lucide-react";
import { apiRequest } from "../services/api";
import { useAuthStore, useUIStore } from "../store/useAppStore";
import type { UserProfile } from "../types";

export function LoginPage() {
  const { setSession } = useAuthStore();
  const { pushToast } = useUIStore();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"login" | "forgot" | "reset">("login");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [devResetHint, setDevResetHint] = useState<string | null>(null);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const resp = await apiRequest<{
        access_token: string;
        refresh_token: string;
        user: UserProfile;
      }>("/api/v1/auth/login", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ email, password }),
      });
      setSession(resp.access_token, resp.refresh_token, resp.user);
      pushToast({
        title: `Welcome back, ${resp.user.full_name}`,
        description: `Signed in to ${resp.user.organization_name}`,
        variant: "success",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const resp = await apiRequest<{ message: string; detail?: string }>(
        "/api/v1/auth/forgot-password",
        {
          method: "POST",
          skipAuth: true,
          body: JSON.stringify({ email }),
        }
      );
      if (resp.detail?.startsWith("DEV_RESET_TOKEN:")) {
        const tok = resp.detail.replace("DEV_RESET_TOKEN:", "");
        setDevResetHint(tok);
        setResetToken(tok);
      }
      pushToast({ title: "Reset instruction generated", description: resp.message, variant: "info" });
      setMode("reset");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const resp = await apiRequest<{ message: string }>("/api/v1/auth/reset-password", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ token: resetToken, new_password: newPassword }),
      });
      pushToast({ title: "Password updated", description: resp.message, variant: "success" });
      setMode("login");
      setPassword("");
      setDevResetHint(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed.");
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = () => {
    setEmail("admin@opspilot.io");
    setPassword("OpsPilot@2026!");
    setError(null);
  };

  return (
    <div className="min-h-screen w-full flex bg-[var(--bg-app)] relative overflow-hidden">
      {/* Subtle architectural background glow */}
      <div
        className="pointer-events-none absolute -top-40 -left-40 w-[520px] h-[520px] rounded-full opacity-25 blur-3xl"
        style={{ background: "radial-gradient(circle, #6366f1 0%, transparent 70%)" }}
      />
      <div
        className="pointer-events-none absolute -bottom-48 -right-40 w-[520px] h-[520px] rounded-full opacity-20 blur-3xl"
        style={{ background: "radial-gradient(circle, #06b6d4 0%, transparent 70%)" }}
      />

      {/* Left Brand Panel */}
      <div className="hidden lg:flex flex-col justify-between w-[48%] p-12 border-r border-[var(--border-subtle)] relative z-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/25">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <div>
            <p className="text-lg font-bold tracking-tight text-[var(--text-primary)]">OPSPILOT</p>
            <p className="text-[11px] uppercase tracking-[0.18em] text-[var(--text-muted)]">
              IT Operations Platform
            </p>
          </div>
        </div>

        <div className="max-w-md space-y-5">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-[var(--text-primary)]">
            One Platform.
            <br />
            <span className="bg-gradient-to-r from-indigo-400 to-cyan-400 bg-clip-text text-transparent">
              Complete IT Control.
            </span>
          </h1>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            Unified enterprise service desk, hardware & software lifecycle management,
            authorized endpoint health telemetry, SLA tracking, and tamper-evident audit
            controls engineered for modern Windows IT teams.
          </p>
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              { label: "RBAC Security", desc: "Argon2id & JWT rotation" },
              { label: "Offline Ready", desc: "Local cache & sync queue" },
              { label: "Live Telemetry", desc: "Opt-in health monitoring" },
              { label: "Audit Trail", desc: "Full compliance logging" },
            ].map((item) => (
              <div key={item.label} className="surface-card rounded-xl p-3.5">
                <p className="text-xs font-semibold text-[var(--text-primary)]">{item.label}</p>
                <p className="text-[11px] text-[var(--text-muted)] mt-0.5">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
          <span>Engineered by KISHORE M.</span>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            OPSPILOT v1.0.0
          </span>
        </div>
      </div>

      {/* Right Sign-In Panel */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10 relative z-10">
        <div className="glass-panel rounded-2xl w-full max-w-md p-8 shadow-2xl">
          <div className="lg:hidden flex items-center gap-2.5 mb-6">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center">
              <Zap className="w-4 h-4 text-white" />
            </div>
            <span className="text-base font-bold tracking-tight">OPSPILOT</span>
          </div>

          <h2 className="text-xl font-semibold text-[var(--text-primary)]">
            {mode === "login"
              ? "Sign in to OPSPILOT"
              : mode === "forgot"
              ? "Reset your password"
              : "Set a new password"}
          </h2>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            {mode === "login"
              ? "Enter your workspace credentials to access the operations console."
              : mode === "forgot"
              ? "We will generate a secure single-use password reset token."
              : "Enter your reset token and choose a strong password."}
          </p>

          {error && (
            <div className="mt-4 rounded-lg bg-rose-500/12 border border-rose-500/30 px-3.5 py-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}

          {mode === "login" && (
            <form onSubmit={handleLogin} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  Work Email
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@company.com"
                    className="input-field pl-10"
                    autoComplete="username"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setMode("forgot");
                      setError(null);
                    }}
                    className="text-xs text-indigo-400 hover:text-indigo-300 cursor-pointer"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type={showPw ? "text" : "password"}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter password"
                    className="input-field pl-10 pr-10"
                    autoComplete="current-password"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    aria-label={showPw ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                  >
                    {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5 mt-1">
                {loading ? "Authenticating..." : "Sign In"}
              </button>
            </form>
          )}

          {mode === "forgot" && (
            <form onSubmit={handleForgot} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  Account Email
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@opspilot.io"
                  className="input-field"
                />
              </div>
              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
                {loading ? "Generating token..." : "Generate Reset Token"}
              </button>
              <button
                type="button"
                onClick={() => setMode("login")}
                className="btn-secondary w-full"
              >
                Back to sign in
              </button>
            </form>
          )}

          {mode === "reset" && (
            <form onSubmit={handleReset} className="mt-6 space-y-4">
              {devResetHint && (
                <div className="rounded-lg bg-amber-500/12 border border-amber-500/30 p-2.5 text-[11px] text-amber-300 break-all">
                  <strong>Dev Mode Reset Token:</strong> {devResetHint}
                </div>
              )}
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  Reset Token
                </label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="input-field pl-10"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  New Strong Password
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 8 chars, upper/lower/digit/symbol"
                  className="input-field"
                />
              </div>
              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
                {loading ? "Updating..." : "Reset Password"}
              </button>
              <button
                type="button"
                onClick={() => setMode("login")}
                className="btn-secondary w-full"
              >
                Back to sign in
              </button>
            </form>
          )}

          {mode === "login" && (
            <div className="mt-6 pt-5 border-t border-[var(--border-subtle)]">
              <div className="flex items-center justify-between gap-2 rounded-xl surface-elevated px-3.5 py-2.5">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-amber-400">
                    Development Demo
                  </p>
                  <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                    admin@opspilot.io / OpsPilot@2026!
                  </p>
                </div>
                <button type="button" onClick={fillDemo} className="btn-secondary text-xs py-1.5 px-2.5">
                  Fill
                </button>
              </div>
              <p className="text-[10px] text-[var(--text-muted)] text-center mt-2">
                Change default credentials before deploying to production.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
