"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { ApiError, deleteConversation, getConversation, listConversations, sendChat } from "@/lib/api";
import type { Category, ChatMessage, ConversationSummary } from "@/types";

interface ChatState {
  messages: ChatMessage[];
  conversationId: number | null;
  loading: boolean;
  error: string | null;
  conversations: ConversationSummary[];
  conversationsLoading: boolean;
  conversationsError: string | null;
  category: Category | null;
  promptVersion: string;
  send: (question: string) => Promise<void>;
  retry: () => Promise<void>;
  newChat: () => void;
  openConversation: (id: number) => Promise<void>;
  removeConversation: (id: number) => Promise<void>;
  setCategory: (c: Category | null) => void;
  setPromptVersion: (v: string) => void;
}

const Ctx = createContext<ChatState | null>(null);
const PV_KEY = "cc.promptVersion";

// localStorage as an external store: SSR-safe (server snapshot is ""), tolerant of blocked storage.
const pvListeners = new Set<() => void>();
const readPv = () => { try { return localStorage.getItem(PV_KEY) ?? ""; } catch { return ""; } };
const subscribePv = (cb: () => void) => { pvListeners.add(cb); return () => { pvListeners.delete(cb); }; };

export function ChatProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [conversationsError, setConversationsError] = useState<string | null>(null);
  const [category, setCategory] = useState<Category | null>(null);
  const promptVersion = useSyncExternalStore(subscribePv, readPv, () => "");
  const lastQuestion = useRef<string | null>(null);
  const requestId = useRef(0); // ignore responses that arrive after the user switched chats

  const setPromptVersion = useCallback((v: string) => {
    try { localStorage.setItem(PV_KEY, v); } catch { /* ignore */ }
    pvListeners.forEach((l) => l());
  }, []);

  const refreshConversations = useCallback(() =>
    listConversations()
      .then((c) => { setConversations(c); setConversationsError(null); })
      .catch((e) => setConversationsError(e instanceof ApiError ? e.message : "Couldn't load conversations."))
      .finally(() => setConversationsLoading(false)), []);

  useEffect(() => { void refreshConversations(); }, [refreshConversations]);

  const goHome = useCallback(() => { if (pathname !== "/") router.push("/"); }, [pathname, router]);

  const run = useCallback(async (question: string, convId: number | null) => {
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    try {
      const res = await sendChat({ question, conversationId: convId, category, promptVersion });
      if (id !== requestId.current) return;
      setConversationId(res.conversation_id);
      setMessages((m) => [...m, {
        key: `a-${res.message_id}`, role: "assistant", content: res.answer, messageId: res.message_id,
        status: res.status, category: res.category, citations: res.citations, warnings: res.warnings,
      }]);
      void refreshConversations();
    } catch (e) {
      if (id !== requestId.current) return;
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, [category, promptVersion, refreshConversations]);

  const send = useCallback(async (question: string) => {
    const q = question.trim();
    if (!q || loading) return;
    goHome();
    lastQuestion.current = q;
    setMessages((m) => [...m, { key: `u-${Date.now()}`, role: "user", content: q }]);
    await run(q, conversationId);
  }, [loading, goHome, run, conversationId]);

  const retry = useCallback(async () => {
    if (lastQuestion.current && !loading) await run(lastQuestion.current, conversationId);
  }, [loading, run, conversationId]);

  const newChat = useCallback(() => {
    requestId.current++;
    setMessages([]); setConversationId(null); setError(null); setLoading(false);
    lastQuestion.current = null;
    goHome();
  }, [goHome]);

  const openConversation = useCallback(async (id: number) => {
    const rid = ++requestId.current;
    goHome();
    setLoading(true); setError(null);
    try {
      const c = await getConversation(id);
      if (rid !== requestId.current) return;
      setConversationId(c.id);
      setMessages(c.messages.map((m) => ({
        key: `${m.role[0]}-${m.id}`, role: m.role, content: m.content,
        messageId: m.role === "assistant" ? m.id : undefined, status: m.status ?? undefined,
        category: m.category, citations: m.citations ?? [], warnings: m.warnings ?? [], helpful: m.helpful ?? null,
      })));
    } catch (e) {
      if (rid === requestId.current) setError(e instanceof ApiError ? e.message : "Couldn't open that conversation.");
    } finally {
      if (rid === requestId.current) setLoading(false);
    }
  }, [goHome]);

  const removeConversation = useCallback(async (id: number) => {
    try {
      await deleteConversation(id);
      setConversations((c) => c.filter((x) => x.id !== id));
      if (id === conversationId) newChat();
    } catch (e) {
      setConversationsError(e instanceof ApiError ? e.message : "Couldn't delete that conversation.");
    }
  }, [conversationId, newChat]);

  const value = useMemo<ChatState>(() => ({
    messages, conversationId, loading, error, conversations, conversationsLoading, conversationsError,
    category, promptVersion, send, retry, newChat, openConversation, removeConversation, setCategory, setPromptVersion,
  }), [messages, conversationId, loading, error, conversations, conversationsLoading, conversationsError,
    category, promptVersion, send, retry, newChat, openConversation, removeConversation, setPromptVersion]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useChat(): ChatState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useChat must be used inside <ChatProvider>");
  return v;
}
