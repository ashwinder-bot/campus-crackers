import { ExternalLink, FileText } from "lucide-react";
import { safeUrl } from "@/lib/utils";
import type { Citation } from "@/types";

export const citeAnchor = (id: string, messageKey: string) => `${messageKey}-cite-${id}`;

/** Small numbered chip rendered inline where the answer cites [S#]. */
export function CitationChip({ citation, label, messageKey }: { citation?: Citation; label: string; messageKey: string }) {
  if (!citation) return null; // invalid markers are already stripped server-side; never show unknown ones
  return (
    <a
      href={`#${citeAnchor(citation.id, messageKey)}`}
      title={`${citation.title}${citation.page ? ` (p. ${citation.page})` : ""}`}
      className="mx-0.5 inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-primary-soft px-1 align-text-top text-[11px] font-semibold text-primary no-underline hover:bg-primary hover:text-primary-foreground"
    >
      {label}
    </a>
  );
}

export function CitationList({ citations, messageKey }: { citations: Citation[]; messageKey: string }) {
  if (!citations.length) return null;
  return (
    <section aria-label="Sources" className="mt-4">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sources</h3>
      <ol className="grid gap-2 sm:grid-cols-2">
        {citations.map((c) => {
          const href = safeUrl(c.url);
          return (
            <li id={citeAnchor(c.id, messageKey)} key={c.id} className="scroll-mt-24 rounded-xl border border-border bg-muted/50 p-3 target:border-primary target:bg-primary-soft">
              <div className="flex items-start gap-2">
                <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-primary-soft text-[11px] font-semibold text-primary">{c.id.replace(/^S/, "")}</span>
                <div className="min-w-0">
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-sm font-medium text-foreground hover:text-primary">
                      <span className="truncate">{c.title}</span><ExternalLink className="h-3 w-3 shrink-0" aria-label="opens in a new tab" />
                    </a>
                  ) : (
                    <span className="flex items-center gap-1 text-sm font-medium"><FileText className="h-3 w-3 shrink-0" /><span className="truncate">{c.title}</span></span>
                  )}
                  <p className="text-xs text-muted-foreground">{c.page ? `Page ${c.page}` : href ? new URL(href).hostname : "Uploaded document"}</p>
                  <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">“{c.snippet}”</p>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
