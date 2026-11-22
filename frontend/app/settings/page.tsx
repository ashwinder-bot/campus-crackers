"use client";

import { useChat } from "@/hooks/chat-context";

const OPTIONS = [
  { value: "", label: "Server default" },
  { value: "v0", label: "v0 — Baseline prompt" },
  { value: "v1", label: "v1 — Structured prompt" },
  { value: "v2", label: "v2 — Advanced prompt (JSON output)" },
];

export default function SettingsPage() {
  const { promptVersion, setPromptVersion } = useChat();
  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-2xl px-4 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <div className="mt-6 rounded-2xl border border-border p-5 shadow-soft">
          <label htmlFor="pv" className="text-sm font-medium">Prompt version</label>
          <p className="mt-0.5 text-xs text-muted-foreground">Choose which system prompt answers your questions. Useful for comparing the course experiments. Stored in this browser only.</p>
          <select id="pv" value={promptVersion} onChange={(e) => setPromptVersion(e.target.value)} className="mt-3 h-10 w-full rounded-xl border border-border bg-background px-3 text-sm">
            {OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
      </div>
    </div>
  );
}
