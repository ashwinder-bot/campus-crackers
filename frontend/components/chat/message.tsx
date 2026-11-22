import { AlertTriangle, Info, Sparkles } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CitationChip, CitationList } from "@/components/chat/citations";
import { FeedbackButtons } from "@/components/chat/feedback";
import { safeUrl } from "@/lib/utils";
import type { ChatMessage } from "@/types";

/** Turn [S1] markers into links our renderer swaps for citation chips. */
const withCiteLinks = (text: string) => text.replace(/\[S(\d+)\]/g, (_, n) => `[${n}](#cite-S${n})`);

function Banner({ message }: { message: ChatMessage }) {
  const conflict = message.warnings?.some((w) => w === "possible_conflict" || w === "model_flagged_contradiction");
  if (message.status === "unsupported" || message.status === "validation_failed") {
    return (
      <div role="note" className="mb-3 flex items-start gap-2 rounded-xl bg-warn-soft px-3 py-2 text-sm text-warn">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{message.status === "unsupported" ? "Couldn't verify this from the official university documents." : "Couldn't confirm the details against the official documents."}</span>
      </div>
    );
  }
  if (message.status === "out_of_scope") {
    return (
      <div role="note" className="mb-3 flex items-start gap-2 rounded-xl bg-muted px-3 py-2 text-sm text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0" /><span>Outside what this helpdesk covers.</span>
      </div>
    );
  }
  if (conflict) {
    return (
      <div role="note" className="mb-3 flex items-start gap-2 rounded-xl bg-warn-soft px-3 py-2 text-sm text-warn">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /><span>Sources may disagree. Please confirm with the relevant department.</span>
      </div>
    );
  }
  return null;
}

export function Message({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-foreground px-4 py-2.5 text-sm text-background">{message.content}</div>
      </div>
    );
  }
  const citations = message.citations ?? [];
  return (
    <div className="flex gap-3">
      <div className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-primary to-accent text-white" aria-hidden><Sparkles className="h-4 w-4" /></div>
      <div className="min-w-0 flex-1" data-testid="assistant-message">
        <Banner message={message} />
        <div className="md text-[15px] leading-relaxed">
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              a({ href, children }) {
                if (href?.startsWith("#cite-")) {
                  const id = href.slice(6);
                  return <CitationChip citation={citations.find((c) => c.id === id)} label={id.replace(/^S/, "")} messageKey={message.key} />;
                }
                const safe = safeUrl(href);
                return safe ? <a href={safe} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;
              },
            }}
          >
            {withCiteLinks(message.content)}
          </ReactMarkdown>
        </div>
        <CitationList citations={citations} messageKey={message.key} />
        {message.messageId !== undefined && <FeedbackButtons messageId={message.messageId} initial={message.helpful ?? null} />}
      </div>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="flex gap-3" role="status" aria-live="polite">
      <div className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-primary to-accent text-white" aria-hidden><Sparkles className="h-4 w-4" /></div>
      <div className="flex items-center gap-2 rounded-2xl bg-muted px-4 py-2.5 text-sm text-muted-foreground">
        <span className="flex gap-1" aria-hidden>
          {[0, 1, 2].map((i) => <span key={i} className="cc-dot h-1.5 w-1.5 rounded-full bg-primary" style={{ animationDelay: `${i * 0.15}s` }} />)}
        </span>
        Searching official documents…
      </div>
    </div>
  );
}
