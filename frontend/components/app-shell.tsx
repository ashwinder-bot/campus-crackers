"use client";

import { Menu } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Logo, Sidebar } from "@/components/sidebar";
import { getHealth } from "@/lib/api";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [demo, setDemo] = useState(false);
  useEffect(() => {
    getHealth().then((h) => setDemo(Boolean(h.demo_mode))).catch(() => { /* banner is optional */ });
  }, []);
  return (
    <div className="flex h-dvh overflow-hidden">
      <aside className="hidden md:block"><Sidebar /></aside>

      {open && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-foreground/30" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 shadow-soft"><Sidebar onNavigate={() => setOpen(false)} onClose={() => setOpen(false)} /></div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-border px-4 py-3 md:hidden">
          <Button variant="ghost" size="icon" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></Button>
          <Logo />
        </header>
        {demo && (
          <div role="status" className="border-b border-warn/30 bg-warn-soft px-4 py-1.5 text-center text-xs text-warn">
            <strong>Demo mode:</strong> answers are picked by an offline stand-in, not a real language model. Retrieval, citations and refusals are the real application code.
          </div>
        )}
        <main className="flex min-h-0 flex-1 flex-col">{children}</main>
      </div>
    </div>
  );
}
