"use client";

import { BookOpen, Building2, CreditCard, FileText, GraduationCap, Info, MessageSquare, Plus, Settings, ShieldCheck, Trash2, X, ClipboardList } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useChat } from "@/hooks/chat-context";
import { cn } from "@/lib/utils";
import type { Category } from "@/types";

const CATEGORIES: { label: string; value: Category; icon: React.ElementType }[] = [
  { label: "Academics", value: "Academics", icon: GraduationCap },
  { label: "Examinations", value: "Examination", icon: ClipboardList },
  { label: "Fees & Finance", value: "Fees & Finance", icon: CreditCard },
  { label: "Hostel", value: "Hostel", icon: Building2 },
  { label: "University Policies", value: "University Policies", icon: FileText },
  { label: "General Queries", value: "General", icon: MessageSquare },
];

const NAV = [
  { href: "/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { href: "/about", label: "About Project", icon: Info },
  { href: "/settings", label: "Settings", icon: Settings },
  { href: "/admin", label: "Admin", icon: ShieldCheck },
];

export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-primary to-accent text-sm font-bold text-white">CC</div>
      <span className="text-[15px] font-semibold tracking-tight">Campus Crackers</span>
    </div>
  );
}

export function Sidebar({ onNavigate, onClose }: { onNavigate?: () => void; onClose?: () => void }) {
  const chat = useChat();
  const pathname = usePathname();
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const done = () => onNavigate?.();

  return (
    <nav aria-label="Sidebar" className="flex h-full w-72 flex-col gap-4 border-r border-border bg-muted/60 p-4">
      <div className="flex items-center justify-between">
        <Link href="/" onClick={() => { chat.newChat(); done(); }} aria-label="Campus Crackers home"><Logo /></Link>
        {onClose && <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close menu"><X className="h-4 w-4" /></Button>}
      </div>

      <Button onClick={() => { chat.newChat(); done(); }} className="w-full justify-start"><Plus className="h-4 w-4" /> New Chat</Button>

      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
        <section aria-labelledby="recent-h">
          <h2 id="recent-h" className="mb-1.5 px-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Recent</h2>
          {chat.conversationsLoading ? (
            <div className="space-y-2 px-1"><Skeleton className="h-8" /><Skeleton className="h-8" /><Skeleton className="h-8" /></div>
          ) : chat.conversationsError ? (
            <p role="alert" className="px-2 text-xs text-danger">{chat.conversationsError}</p>
          ) : chat.conversations.length === 0 ? (
            <p className="px-2 text-xs text-muted-foreground">No conversations yet.</p>
          ) : (
            <ul className="space-y-0.5">
              {chat.conversations.map((c) => (
                <li key={c.id} className={cn("group flex items-center rounded-lg", chat.conversationId === c.id && pathname === "/" ? "bg-background shadow-soft" : "hover:bg-background/70")}>
                  {confirmId === c.id ? (
                    <div className="flex w-full items-center justify-between gap-2 px-2 py-1.5 text-xs">
                      <span>Delete this chat?</span>
                      <span className="flex gap-1">
                        <Button size="sm" variant="outline" onClick={() => setConfirmId(null)}>Cancel</Button>
                        <Button size="sm" className="bg-danger hover:bg-danger/90" onClick={() => { setConfirmId(null); void chat.removeConversation(c.id); }}>Delete</Button>
                      </span>
                    </div>
                  ) : (
                    <>
                      <button onClick={() => { void chat.openConversation(c.id); done(); }} className="min-w-0 flex-1 truncate px-2.5 py-2 text-left text-sm" title={c.title}>{c.title}</button>
                      <button onClick={() => setConfirmId(c.id)} aria-label={`Delete conversation: ${c.title}`} className="mr-1 rounded-md p-1.5 text-muted-foreground opacity-0 hover:bg-muted hover:text-danger focus-visible:opacity-100 group-hover:opacity-100">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="cat-h">
          <h2 id="cat-h" className="mb-1.5 px-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Categories</h2>
          <ul className="space-y-0.5">
            {CATEGORIES.map(({ label, value, icon: Icon }) => {
              const active = chat.category === value;
              return (
                <li key={value}>
                  <button
                    aria-pressed={active}
                    onClick={() => { chat.setCategory(active ? null : value); done(); }}
                    className={cn("flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors", active ? "bg-primary-soft font-medium text-primary" : "hover:bg-background/70")}
                  >
                    <Icon className="h-4 w-4" />{label}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      </div>

      <ul className="space-y-0.5 border-t border-border pt-3">
        {NAV.map(({ href, label, icon: Icon }) => (
          <li key={href}>
            <Link href={href} onClick={done} aria-current={pathname === href ? "page" : undefined}
              className={cn("flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors", pathname === href ? "bg-background font-medium shadow-soft" : "hover:bg-background/70")}>
              <Icon className="h-4 w-4" />{label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
