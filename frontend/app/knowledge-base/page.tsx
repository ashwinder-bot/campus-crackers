"use client";

import { ExternalLink } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, listDocuments } from "@/lib/api";
import { safeUrl } from "@/lib/utils";
import type { DocumentInfo } from "@/types";

const STATUS = { indexed: "ok", pending: "warn", failed: "danger" } as const;

export default function KnowledgeBase() {
  const [docs, setDocs] = useState<DocumentInfo[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("");
  const [type, setType] = useState("");

  useEffect(() => {
    listDocuments().then(setDocs).catch((e) => setError(e instanceof ApiError ? e.message : "Couldn't load documents."));
  }, []);

  const departments = useMemo(() => [...new Set((docs ?? []).map((d) => d.department))].sort(), [docs]);
  const types = useMemo(() => [...new Set((docs ?? []).map((d) => d.doc_type))].sort(), [docs]);
  const shown = (docs ?? []).filter((d) =>
    (!dept || d.department === dept) && (!type || d.doc_type === type) &&
    (!q || `${d.title} ${d.source_url ?? ""}`.toLowerCase().includes(q.toLowerCase())));

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-5xl px-4 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">Knowledge Base</h1>
        <p className="mt-1 text-sm text-muted-foreground">The official documents Campus Crackers answers from. Nothing outside this list is used for university facts.</p>

        {error ? (
          <p role="alert" className="mt-6 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger">{error}</p>
        ) : docs === null ? (
          <div className="mt-6 space-y-2"><Skeleton className="h-12" /><Skeleton className="h-12" /><Skeleton className="h-12" /></div>
        ) : docs.length === 0 ? (
          <p className="mt-6 rounded-xl bg-muted px-4 py-6 text-center text-sm text-muted-foreground">No documents have been indexed yet. An administrator needs to ingest the university sources first.</p>
        ) : (
          <>
          <div className="mt-6 flex flex-wrap gap-2">
            <input aria-label="Search documents" placeholder="Search documents…" value={q} onChange={(e) => setQ(e.target.value)} className="h-9 min-w-48 flex-1 rounded-xl border border-border px-3 text-sm" />
            <select aria-label="Filter by department" value={dept} onChange={(e) => setDept(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-2 text-sm">
              <option value="">All departments</option>{departments.map((d) => <option key={d}>{d}</option>)}
            </select>
            <select aria-label="Filter by type" value={type} onChange={(e) => setType(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-2 text-sm">
              <option value="">All types</option>{types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          <p className="mt-2 text-xs text-muted-foreground" role="status">Showing {shown.length} of {docs.length} documents</p>
          <div className="mt-3 overflow-x-auto rounded-2xl border border-border shadow-soft">
            <table className="w-full text-left text-sm">
              <thead className="bg-muted text-xs uppercase tracking-wide text-muted-foreground">
                <tr><th className="px-4 py-2.5">Document</th><th className="px-4 py-2.5">Department</th><th className="px-4 py-2.5">Type</th><th className="px-4 py-2.5">Status</th><th className="px-4 py-2.5">Last indexed</th></tr>
              </thead>
              <tbody>
                {shown.map((d) => {
                  const href = safeUrl(d.source_url);
                  return (
                    <tr key={d.id} className="border-t border-border">
                      <td className="max-w-md px-4 py-3">
                        {href ? <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium hover:text-primary"><span className="line-clamp-2">{d.title}</span><ExternalLink className="h-3 w-3 shrink-0" /></a> : <span className="font-medium">{d.title}</span>}
                        {d.error && <p className="mt-0.5 text-xs text-danger">{d.error}</p>}
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{d.department}</td>
                      <td className="px-4 py-3"><Badge>{d.doc_type}</Badge></td>
                      <td className="px-4 py-3"><Badge variant={STATUS[d.status]}>{d.status}</Badge></td>
                      <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{d.last_indexed ? new Date(d.last_indexed).toLocaleDateString() : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {shown.length === 0 && <p className="px-4 py-6 text-center text-sm text-muted-foreground">No documents match these filters.</p>}
          </div>
          </>
        )}
      </div>
    </div>
  );
}
