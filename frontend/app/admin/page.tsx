"use client";

import { Lock } from "lucide-react";
import { useState } from "react";
import { AnalyticsPanel } from "@/components/admin/analytics-panel";
import { DocumentsPanel } from "@/components/admin/documents-panel";
import { Button } from "@/components/ui/button";
import { ApiError, adminVerify, basicAuth } from "@/lib/api";
import { cn } from "@/lib/utils";

export default function AdminPage() {
  // Credentials are kept in memory only (not localStorage/sessionStorage): a refresh logs out.
  const [auth, setAuth] = useState<string | null>(null);
  const [user, setUser] = useState("");
  const [pass, setPass] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<"documents" | "analytics">("documents");

  async function login(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    const header = basicAuth(user, pass);
    try {
      await adminVerify(header);
      setAuth(header); setPass("");
    } catch (err) {
      setError(err instanceof ApiError ? (err.status === 401 ? "Invalid username or password." : err.message) : "Login failed.");
    } finally {
      setBusy(false);
    }
  }

  if (!auth) {
    return (
      <div className="flex flex-1 items-center justify-center px-4">
        <form onSubmit={login} className="w-full max-w-sm space-y-3 rounded-2xl border border-border p-6 shadow-soft">
          <div className="flex items-center gap-2"><Lock className="h-4 w-4 text-primary" /><h1 className="text-lg font-semibold">Admin sign in</h1></div>
          <p className="text-xs text-muted-foreground">Document management and analytics are restricted to administrators.</p>
          <input aria-label="Username" autoComplete="username" value={user} onChange={(e) => setUser(e.target.value)} placeholder="Username" className="h-10 w-full rounded-xl border border-border px-3 text-sm" />
          <input aria-label="Password" type="password" autoComplete="current-password" value={pass} onChange={(e) => setPass(e.target.value)} placeholder="Password" className="h-10 w-full rounded-xl border border-border px-3 text-sm" />
          {error && <p role="alert" className="text-sm text-danger">{error}</p>}
          <Button type="submit" className="w-full" disabled={busy || !user || !pass}>{busy ? "Signing in…" : "Sign in"}</Button>
        </form>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-5xl px-4 py-8">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold tracking-tight">Admin</h1>
          <Button variant="outline" size="sm" onClick={() => setAuth(null)}>Sign out</Button>
        </div>
        <div role="tablist" className="mt-5 flex gap-1 border-b border-border">
          {(["documents", "analytics"] as const).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
              className={cn("-mb-px border-b-2 px-4 py-2 text-sm capitalize", tab === t ? "border-primary font-medium text-primary" : "border-transparent text-muted-foreground hover:text-foreground")}>{t === "analytics" ? "Evaluation dashboard" : "Documents"}</button>
          ))}
        </div>
        <div className="mt-6">
          {tab === "documents" ? <DocumentsPanel auth={auth} onAuthError={() => { setAuth(null); setError("Session expired. Please sign in again."); }} /> : <AnalyticsPanel auth={auth} />}
        </div>
      </div>
    </div>
  );
}
