"use client";

import { Loader2, RefreshCw, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, adminDelete, adminIngest, adminReindex, adminUpload, listDocuments } from "@/lib/api";
import type { DocumentInfo } from "@/types";

const MAX_MB = 15;
const STATUS = { indexed: "ok", pending: "warn", failed: "danger" } as const;
const msg = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong.");

export function DocumentsPanel({ auth, onAuthError }: { auth: string; onAuthError: () => void }) {
  const [docs, setDocs] = useState<DocumentInfo[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [ingestErrors, setIngestErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<number | null>(null);
  const [urls, setUrls] = useState("");
  const [follow, setFollow] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [dept, setDept] = useState("");

  const load = useCallback(
    () => listDocuments().then((d) => { setDocs(d); setError(null); }).catch((e) => setError(msg(e))), []);
  useEffect(() => { void load(); }, [load]);

  async function act(label: string, fn: () => Promise<string | void>) {
    setBusy(label); setError(null); setNotice(null);
    try {
      const n = await fn();
      if (n) setNotice(n);
      await load();
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return onAuthError();
      setError(msg(e));
    } finally {
      setBusy(null);
    }
  }

  const failed = (docs ?? []).filter((d) => d.status === "failed");

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-2">
        <form className="space-y-3 rounded-2xl border border-border p-4 shadow-soft" onSubmit={(e) => {
          e.preventDefault();
          if (!file) return;
          if (file.size > MAX_MB * 1024 * 1024) return setError(`File exceeds ${MAX_MB} MB.`);
          void act("upload", async () => { const d = await adminUpload(auth, file, title || undefined, dept || undefined); setFile(null); setTitle(""); return `Uploaded “${d.title}” (${d.status}).`; });
        }}>
          <h3 className="text-sm font-semibold">Upload a document</h3>
          <input aria-label="Document file" type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primary-soft file:px-3 file:py-2 file:text-primary" />
          <input aria-label="Title (optional)" placeholder="Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} className="h-10 w-full rounded-xl border border-border px-3 text-sm" />
          <input aria-label="Department (optional)" placeholder="Department (optional, e.g. Registrar Office)" value={dept} onChange={(e) => setDept(e.target.value)} className="h-10 w-full rounded-xl border border-border px-3 text-sm" />
          <Button type="submit" disabled={!file || busy !== null}>{busy === "upload" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />} Upload &amp; index</Button>
          <p className="text-xs text-muted-foreground">PDF, DOCX or TXT, up to {MAX_MB} MB. Scanned PDFs without a text layer are rejected.</p>
        </form>

        <form className="space-y-3 rounded-2xl border border-border p-4 shadow-soft" onSubmit={(e) => {
          e.preventDefault();
          const list = urls.split("\n").map((u) => u.trim()).filter(Boolean);
          if (!list.length) return;
          void act("ingest", async () => {
            const r = await adminIngest(auth, list, follow, 10);
            setIngestErrors(r.errors); setUrls("");
            return `Processed ${r.documents.length} document(s)${r.errors.length ? `, ${r.errors.length} error(s)` : ""}.`;
          });
        }}>
          <h3 className="text-sm font-semibold">Ingest public webpages</h3>
          <textarea aria-label="URLs, one per line" rows={3} placeholder="https://www.bennett.edu.in/examination-department/" value={urls} onChange={(e) => setUrls(e.target.value)} className="w-full rounded-xl border border-border px-3 py-2 text-sm" />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> Also index linked PDFs (up to 10)</label>
          <Button type="submit" disabled={!urls.trim() || busy !== null}>{busy === "ingest" ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />} Fetch &amp; index</Button>
          <p className="text-xs text-muted-foreground">Only hosts on the server&apos;s allowlist are accepted.</p>
        </form>
      </div>

      {notice && <p role="status" className="rounded-xl bg-ok-soft px-4 py-2.5 text-sm text-ok">{notice}</p>}
      {error && <p role="alert" className="rounded-xl bg-danger-soft px-4 py-2.5 text-sm text-danger">{error}</p>}
      {ingestErrors.length > 0 && (
        <section aria-label="Ingestion errors" className="rounded-2xl border border-warn/30 bg-warn-soft p-4 text-sm text-warn">
          <h3 className="font-semibold">Last ingestion: {ingestErrors.length} error(s)</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">{ingestErrors.map((e, i) => <li key={i} className="break-all">{e}</li>)}</ul>
        </section>
      )}
      {failed.length > 0 && (
        <section aria-label="Failed documents" className="rounded-2xl border border-danger/30 bg-danger-soft p-4 text-sm text-danger">
          <h3 className="font-semibold">{failed.length} document(s) failed to index</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">{failed.map((d) => <li key={d.id}>{d.title}: {d.error}</li>)}</ul>
        </section>
      )}

      {docs === null ? <p className="text-sm text-muted-foreground">Loading…</p> : docs.length === 0 ? (
        <p className="rounded-xl bg-muted px-4 py-6 text-center text-sm text-muted-foreground">No documents yet. Upload a file or ingest a webpage above.</p>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-border shadow-soft">
          <table className="w-full text-left text-sm">
            <thead className="bg-muted text-xs uppercase tracking-wide text-muted-foreground"><tr><th className="px-4 py-2.5">Document</th><th className="px-4 py-2.5">Type</th><th className="px-4 py-2.5">Status</th><th className="px-4 py-2.5">Chunks</th><th className="px-4 py-2.5 text-right">Actions</th></tr></thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id} className="border-t border-border">
                  <td className="max-w-sm px-4 py-3"><span className="line-clamp-2 font-medium">{d.title}</span><span className="text-xs text-muted-foreground">{d.department}</span></td>
                  <td className="px-4 py-3"><Badge>{d.doc_type}</Badge></td>
                  <td className="px-4 py-3"><Badge variant={STATUS[d.status]}>{d.status}</Badge></td>
                  <td className="px-4 py-3 tabular-nums">{d.chunk_count}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1.5">
                      {confirm === d.id ? (
                        <>
                          <span className="self-center text-xs">Delete?</span>
                          <Button size="sm" variant="outline" onClick={() => setConfirm(null)}>Cancel</Button>
                          <Button size="sm" className="bg-danger hover:bg-danger/90" aria-label={`Confirm delete ${d.title}`} onClick={() => { setConfirm(null); void act(`del-${d.id}`, async () => { await adminDelete(auth, d.id); return `Deleted “${d.title}”.`; }); }}>Delete</Button>
                        </>
                      ) : (
                        <>
                          {d.source_url && <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Re-index ${d.title}`} onClick={() => void act(`re-${d.id}`, async () => { const r = await adminReindex(auth, d.id); return `Re-indexed “${r.title}” (${r.status}).`; })}><RefreshCw className="h-3 w-3" /> Re-index</Button>}
                          <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Delete ${d.title}`} onClick={() => setConfirm(d.id)}><Trash2 className="h-3 w-3" /></Button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
