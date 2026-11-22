import type { Analytics, Category, ChatResponse, ConversationDetail, ConversationSummary, DocumentInfo, IngestResult } from "@/types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    // JSON bodies get a JSON content type; FormData must be left for the browser to set (multipart boundary).
    const headers: Record<string, string> = { ...(init?.headers as Record<string, string> | undefined) };
    if (typeof init?.body === "string") headers["Content-Type"] = "application/json";
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the Campus Crackers server. Is the backend running?");
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (res.status === 422) detail = "That question couldn't be processed. Please check its length.";
    } catch { /* non-JSON error body */ }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export interface ChatParams {
  question: string;
  conversationId?: number | null;
  category?: Category | null;
  promptVersion?: string | null;
}

export const sendChat = (p: ChatParams) =>
  request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify({
      question: p.question,
      conversation_id: p.conversationId ?? null,
      category: p.category ?? null,
      prompt_version: p.promptVersion || null,
    }),
  });

export const listConversations = () => request<ConversationSummary[]>("/conversations");
export const getConversation = (id: number) => request<ConversationDetail>(`/conversations/${id}`);
export const deleteConversation = (id: number) => request<void>(`/conversations/${id}`, { method: "DELETE" });
export const listDocuments = () => request<DocumentInfo[]>("/documents");

export const postFeedback = (messageId: number, helpful: boolean) =>
  request<{ message_id: number; helpful: boolean }>("/feedback", { method: "POST", body: JSON.stringify({ message_id: messageId, helpful }) });

// ---- Admin (HTTP Basic). Credentials live in React memory only; never persisted. ----
export const basicAuth = (user: string, pass: string) => {
  const bytes = new TextEncoder().encode(`${user}:${pass}`);
  return `Basic ${btoa(String.fromCharCode(...bytes))}`;
};
const a = (auth: string) => ({ headers: { Authorization: auth } });

export const adminVerify = (auth: string) => request<{ ok: boolean }>("/admin/verify", a(auth));
export const getAnalytics = (auth: string) => request<Analytics>("/analytics", a(auth));
export const adminUpload = (auth: string, file: File, title?: string, department?: string) => {
  const fd = new FormData();
  fd.append("file", file);
  if (title) fd.append("title", title);
  if (department) fd.append("department", department);
  return request<DocumentInfo>("/documents/upload", { method: "POST", body: fd, ...a(auth) });
};
export const adminIngest = (auth: string, urls: string[], followPdfs: boolean, maxPdfs: number) =>
  request<IngestResult>("/documents/ingest", { method: "POST", body: JSON.stringify({ urls, follow_pdfs: followPdfs, max_pdfs: maxPdfs }), ...a(auth) });
export const adminReindex = (auth: string, id: number) => request<DocumentInfo>(`/documents/${id}/reindex`, { method: "POST", ...a(auth) });
export const adminDelete = (auth: string, id: number) => request<void>(`/documents/${id}`, { method: "DELETE", ...a(auth) });

export const getHealth = () => request<{ status: string; demo_mode?: boolean }>("/health");
