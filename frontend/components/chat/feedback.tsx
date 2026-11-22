"use client";

import { ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { postFeedback } from "@/lib/api";
import { cn } from "@/lib/utils";

export function FeedbackButtons({ messageId, initial }: { messageId: number; initial: boolean | null }) {
  const [vote, setVote] = useState<boolean | null>(initial);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);

  async function choose(helpful: boolean) {
    if (busy || vote === helpful) return;
    const prev = vote;
    setVote(helpful); setError(false); setBusy(true); // optimistic, rolled back on failure
    try {
      await postFeedback(messageId, helpful);
    } catch {
      setVote(prev); setError(true);
    } finally {
      setBusy(false);
    }
  }

  const btn = (helpful: boolean, label: string, Icon: typeof ThumbsUp) => (
    <button
      type="button" onClick={() => void choose(helpful)} aria-pressed={vote === helpful}
      className={cn("inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs transition-colors",
        vote === helpful ? "border-primary bg-primary-soft text-primary" : "border-border text-muted-foreground hover:bg-muted")}
    >
      <Icon className="h-3.5 w-3.5" />{label}
    </button>
  );

  return (
    <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Rate this answer">
      {btn(true, "Helpful", ThumbsUp)}
      {btn(false, "Not Helpful", ThumbsDown)}
      {vote !== null && !error && <span className="text-xs text-muted-foreground" role="status">Thanks for the feedback.</span>}
      {error && <span className="text-xs text-danger" role="alert">Couldn&apos;t save your feedback. Try again.</span>}
    </div>
  );
}
