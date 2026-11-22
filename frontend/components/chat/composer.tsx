"use client";

import { ArrowUp, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useChat } from "@/hooks/chat-context";

const MAX = 1000;

export function Composer({ autoFocus = false }: { autoFocus?: boolean }) {
  const { send, loading, category, setCategory } = useChat();
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [text]);

  const submit = () => {
    const q = text.trim();
    if (!q || loading) return;
    setText("");
    void send(q);
  };

  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }} className="w-full">
      <div className="rounded-2xl border border-border bg-background p-2 shadow-soft focus-within:border-primary/60">
        {category && (
          <div className="px-2 pb-1 pt-1">
            <Badge variant="primary">
              Topic: {category === "Examination" ? "Examinations" : category}
              <button type="button" onClick={() => setCategory(null)} aria-label="Clear topic filter" className="rounded-full hover:bg-primary/10"><X className="h-3 w-3" /></button>
            </Badge>
          </div>
        )}
        <div className="flex items-end gap-2">
          <textarea
            ref={ref}
            autoFocus={autoFocus}
            rows={1}
            value={text}
            maxLength={MAX}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }}
            placeholder="Ask about exams, fees, hostel, attendance…"
            aria-label="Ask a question"
            className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-[15px] outline-none placeholder:text-muted-foreground"
          />
          <Button type="submit" size="icon" disabled={!text.trim() || loading} aria-label="Send question"><ArrowUp className="h-4 w-4" /></Button>
        </div>
      </div>
      <p className="mt-2 px-1 text-center text-xs text-muted-foreground">
        {text.length > MAX - 100 ? `${text.length}/${MAX} · ` : ""}Answers come only from indexed official documents. Verify important details with the university.
      </p>
    </form>
  );
}
