"use client";

import { AlertCircle, RotateCcw } from "lucide-react";
import { useEffect, useRef } from "react";
import { Composer } from "@/components/chat/composer";
import { Message, TypingIndicator } from "@/components/chat/message";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useChat } from "@/hooks/chat-context";

/** Phrased as things to look up, not as claims — the assistant retrieves before it answers. */
export const SUGGESTIONS = [
  "What is the university's examination policy?",
  "Where can I find the fee structure?",
  "How can I contact the Registrar?",
  "Where can I find hostel-related rules?",
  "What is the attendance policy?",
];

export function ChatView() {
  const { messages, loading, error, send, retry } = useChat();
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => { bottom.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [messages, loading, error]);

  if (messages.length === 0 && !loading && !error) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-4 py-10">
        <div className="w-full max-w-2xl">
          <h1 className="text-center text-3xl font-semibold tracking-tight sm:text-4xl">Hey! Welcome to Campus Crackers.</h1>
          <p className="mt-2 text-center text-muted-foreground">Your AI-powered Bennett University Helpdesk.</p>
          <div className="mt-8"><Composer autoFocus /></div>
          <ul className="mt-6 grid gap-2.5 sm:grid-cols-2" aria-label="Suggested questions">
            {SUGGESTIONS.map((s, i) => (
              <li key={s} className={i === SUGGESTIONS.length - 1 ? "sm:col-span-2" : undefined}>
                <button onClick={() => void send(s)} className="h-full w-full text-left">
                  <Card className="px-4 py-3 text-sm transition-all hover:-translate-y-px hover:border-primary/50">{s}</Card>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="flex-1 overflow-y-auto" aria-live="polite">
        <div className="mx-auto w-full max-w-3xl space-y-6 px-4 py-6">
          {messages.map((m) => <Message key={m.key} message={m} />)}
          {loading && <TypingIndicator />}
          {error && (
            <div role="alert" className="flex items-start gap-3 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="flex-1">{error}</div>
              {messages.length > 0 && <Button size="sm" variant="outline" onClick={() => void retry()}><RotateCcw className="h-3 w-3" /> Retry</Button>}
            </div>
          )}
          <div ref={bottom} />
        </div>
      </div>
      <div className="mx-auto w-full max-w-3xl px-4 pb-4"><Composer /></div>
    </>
  );
}
