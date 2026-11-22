import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/app-shell";
import { ChatView, SUGGESTIONS } from "@/components/chat/chat-view";
import { ChatProvider } from "@/hooks/chat-context";
import type { ChatResponse } from "@/types";

type Handler = (body: Record<string, unknown> | undefined) => { status?: number; json?: unknown } | Promise<{ status?: number; json?: unknown }>;

/** Minimal fetch router for the backend endpoints the UI uses. */
function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: Record<string, unknown> | undefined }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace(/^.*\/api/, "");
    const key = `${init?.method ?? "GET"} ${path}`;
    const body = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ key, body });
    const handler = routes[key] ?? (key.startsWith("GET /conversations") && !routes[key] ? () => ({ json: [] }) : undefined);
    if (!handler) return new Response("{}", { status: 404 });
    const r = await handler(body);
    return new Response(r.status === 204 ? null : JSON.stringify(r.json ?? {}), { status: r.status ?? 200 });
  }));
  return calls;
}

const answer = (over: Partial<ChatResponse> = {}): ChatResponse => ({
  conversation_id: 1, message_id: 10, category: "Attendance", status: "answered", top_score: 0.8,
  prompt_version: "v2", warnings: [],
  answer: "**Direct Answer** You need a minimum of 75% attendance [S1].",
  citations: [{ id: "S1", document_id: 1, title: "Attendance Notice", url: "https://www.bennett.edu.in/att.pdf", page: 2, snippet: "Students must maintain 75% attendance", score: 0.8 }],
  ...over,
});

const setup = () => render(<ChatProvider><AppShell><ChatView /></AppShell></ChatProvider>);

describe("empty state", () => {
  it("shows the welcome copy and the five suggestions", async () => {
    mockApi({});
    setup();
    expect(screen.getByRole("heading", { name: "Hey! Welcome to Campus Crackers." })).toBeInTheDocument();
    expect(screen.getByText("Your AI-powered Bennett University Helpdesk.")).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Suggested questions" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
    expect(SUGGESTIONS).toContain("What is the attendance policy?");
    expect(await screen.findByText("No conversations yet.")).toBeInTheDocument();
  });
});

describe("asking a question", () => {
  it("sends the question, shows a typing indicator, then the answer with a citation chip and source card", async () => {
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const calls = mockApi({ "POST /chat": async () => { await gate; return { json: answer() }; } });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "What is the attendance policy?{Enter}");

    expect(await screen.findByText("Searching official documents…")).toBeInTheDocument();
    expect(screen.getByText("What is the attendance policy?")).toBeInTheDocument();
    release();

    const msg = await screen.findByTestId("assistant-message");
    expect(within(msg).getByText(/minimum of 75% attendance/)).toBeInTheDocument();
    expect(screen.queryByText("Searching official documents…")).not.toBeInTheDocument();
    const chip = within(msg).getAllByTitle("Attendance Notice (p. 2)")[0];
    expect(chip).toHaveTextContent("1");
    const source = within(msg).getByRole("link", { name: /Attendance Notice/ });
    expect(source).toHaveAttribute("href", "https://www.bennett.edu.in/att.pdf");
    expect(source).toHaveAttribute("target", "_blank");
    expect(source).toHaveAttribute("rel", expect.stringContaining("noopener"));
    expect(within(msg).getByText("Page 2")).toBeInTheDocument();

    const chat = calls.find((c) => c.key === "POST /chat")!;
    expect(chat.body).toMatchObject({ question: "What is the attendance policy?", conversation_id: null });
  });

  it("sends a suggestion as an ordinary query", async () => {
    const calls = mockApi({ "POST /chat": () => ({ json: answer() }) });
    setup();
    await userEvent.click(screen.getByText("How can I contact the Registrar?"));
    await screen.findByTestId("assistant-message");
    expect(calls.find((c) => c.key === "POST /chat")!.body?.question).toBe("How can I contact the Registrar?");
  });

  it("does not send empty input or Shift+Enter, and passes a selected category", async () => {
    const calls = mockApi({ "POST /chat": () => ({ json: answer() }) });
    setup();
    const box = screen.getByLabelText("Ask a question");
    await userEvent.type(box, "   {Enter}");
    await userEvent.type(box, "line one{Shift>}{Enter}{/Shift}line two");
    expect(calls.filter((c) => c.key === "POST /chat")).toHaveLength(0);
    expect(screen.getByLabelText("Send question")).toBeEnabled();

    await userEvent.click(screen.getByRole("button", { name: "Hostel" }));
    await userEvent.type(box, "{Enter}");
    await screen.findByTestId("assistant-message");
    expect(calls.find((c) => c.key === "POST /chat")!.body).toMatchObject({ category: "Hostel", question: "line one\nline two" });
  });

  it("flags unsupported answers and shows no sources", async () => {
    mockApi({ "POST /chat": () => ({ json: answer({ status: "unsupported", citations: [], answer: "I couldn't verify this from the available official university documents." }) }) });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "exact fine for missed exam?{Enter}");
    const msg = await screen.findByTestId("assistant-message");
    expect(within(msg).getByRole("note")).toHaveTextContent("Couldn't verify this");
    expect(within(msg).queryByRole("region", { name: "Sources" })).not.toBeInTheDocument();
  });

  it("never renders non-http(s) citation URLs as links, nor chips for unknown ids", async () => {
    mockApi({ "POST /chat": () => ({ json: answer({
      answer: "Fact [S1]. Made-up [S7]. [click](javascript:alert(1))",
      citations: [{ id: "S1", document_id: 1, title: "Bad Link Doc", url: "javascript:alert(1)", page: null, snippet: "x", score: 0.5 }],
    }) }) });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "q{Enter}");
    const msg = await screen.findByTestId("assistant-message");
    expect(msg.querySelector('a[href^="javascript"]')).toBeNull();
    expect(within(msg).queryByTitle(/S7/)).toBeNull();
    expect(within(msg).getByText("Bad Link Doc").closest("a")).toBeNull();
  });
});

describe("errors", () => {
  it("shows a friendly error, keeps the question, and retries without duplicating it", async () => {
    let fail = true;
    const calls = mockApi({ "POST /chat": () => (fail ? { status: 503, json: { detail: "OPENAI_API_KEY is not configured; the assistant cannot answer yet." } } : { json: answer() }) });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "attendance?{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("OPENAI_API_KEY is not configured");
    expect(screen.getByText("attendance?")).toBeInTheDocument();

    fail = false;
    await userEvent.click(screen.getByRole("button", { name: /Retry/ }));
    await screen.findByTestId("assistant-message");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getAllByText("attendance?")).toHaveLength(1);
    expect(calls.filter((c) => c.key === "POST /chat")).toHaveLength(2);
  });

  it("explains when the server is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => { if (String(url).includes("/chat")) throw new TypeError("fetch failed"); return new Response("[]"); }));
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "hi{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("Can't reach the Campus Crackers server");
  });
});

describe("conversation history", () => {
  const convs = [{ id: 1, title: "What is the attendance policy?" }, { id: 2, title: "Hostel rules?" }];

  it("lists, reopens and deletes (with confirmation) conversations", async () => {
    let list = [...convs];
    const calls = mockApi({
      "GET /conversations": () => ({ json: list }),
      "GET /conversations/2": () => ({ json: { id: 2, title: "Hostel rules?", messages: [
        { id: 5, role: "user", content: "Hostel rules?", category: null, status: null, citations: null, warnings: null },
        { id: 6, role: "assistant", content: "Residents return by 10 PM [S1].", category: "Hostel", status: "answered", warnings: [],
          citations: [{ id: "S1", document_id: 3, title: "Hostel Rules", url: null, page: null, snippet: "return by 10 PM", score: 0.7 }] },
      ] } }),
      "DELETE /conversations/2": () => { list = list.filter((c) => c.id !== 2); return { status: 204 }; },
    });
    setup();
    const open = await screen.findByRole("button", { name: "Hostel rules?" });
    await userEvent.click(open);
    const msg = await screen.findByTestId("assistant-message");
    expect(within(msg).getByText(/Residents return by 10 PM/)).toBeInTheDocument();
    expect(within(msg).getByText("Uploaded document")).toBeInTheDocument(); // no URL → honest label

    await userEvent.click(screen.getByRole("button", { name: "Delete conversation: Hostel rules?" }));
    expect(calls.some((c) => c.key === "DELETE /conversations/2")).toBe(false); // needs confirmation
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /conversations/2")).toBe(true));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Hostel rules?" })).not.toBeInTheDocument());
    expect(screen.getByRole("heading", { name: /Welcome to Campus Crackers/ })).toBeInTheDocument(); // deleted the open chat → reset
  });

  it("starts a fresh conversation with New Chat", async () => {
    const calls = mockApi({ "POST /chat": () => ({ json: answer() }) });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "first{Enter}");
    await screen.findByTestId("assistant-message");
    await userEvent.click(screen.getAllByRole("button", { name: /New Chat/ })[0]);
    expect(screen.getByRole("heading", { name: /Welcome to Campus Crackers/ })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Ask a question"), "second{Enter}");
    await screen.findByTestId("assistant-message");
    const chats = calls.filter((c) => c.key === "POST /chat");
    expect(chats[1].body?.conversation_id).toBeNull();
  });

  it("reuses the conversation id for follow-ups", async () => {
    const calls = mockApi({ "POST /chat": () => ({ json: answer() }) });
    setup();
    await userEvent.type(screen.getByLabelText("Ask a question"), "first{Enter}");
    await screen.findByTestId("assistant-message");
    await userEvent.type(screen.getByLabelText("Ask a question"), "and hostel?{Enter}");
    await waitFor(() => expect(calls.filter((c) => c.key === "POST /chat")).toHaveLength(2));
    expect(calls.filter((c) => c.key === "POST /chat")[1].body?.conversation_id).toBe(1);
  });
});

describe("demo mode banner", () => {
  it("shows a banner when the server reports demo mode", async () => {
    mockApi({ "GET /health": () => ({ json: { status: "ok", demo_mode: true } }) });
    setup();
    expect(await screen.findByText(/answers are picked by an offline stand-in/)).toBeInTheDocument();
  });

  it("shows no banner in normal mode, or when health is unreachable", async () => {
    mockApi({ "GET /health": () => ({ json: { status: "ok", demo_mode: false } }) });
    const { unmount } = setup();
    await screen.findByText("No conversations yet.");
    expect(screen.queryByText(/offline stand-in/)).not.toBeInTheDocument();
    unmount();
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    setup();
    await screen.findByRole("heading", { name: /Welcome to Campus Crackers/ });
    expect(screen.queryByText(/offline stand-in/)).not.toBeInTheDocument();
  });
});
