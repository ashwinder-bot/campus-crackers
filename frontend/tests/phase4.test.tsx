import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import AdminPage from "@/app/admin/page";
import KnowledgeBase from "@/app/knowledge-base/page";
import { FeedbackButtons } from "@/components/chat/feedback";
import type { Analytics, DocumentInfo } from "@/types";

type Req = { key: string; body?: unknown; auth?: string | null; isForm: boolean };
type Reply = { status?: number; json?: unknown };

function mockApi(routes: Record<string, (req: Req) => Reply>) {
  const calls: Req[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.replace(/^.*\/api/, "")}`;
    const headers = (init?.headers ?? {}) as Record<string, string>;
    const req: Req = { key, body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body, auth: headers.Authorization ?? null, isForm: init?.body instanceof FormData };
    calls.push(req);
    const r = routes[key]?.(req);
    if (!r) return new Response("{}", { status: 404 });
    return new Response(r.status === 204 ? null : JSON.stringify(r.json ?? {}), { status: r.status ?? 200 });
  }));
  return calls;
}

const doc = (o: Partial<DocumentInfo>): DocumentInfo => ({
  id: 1, title: "Doc", source_url: "https://www.bennett.edu.in/x/", filename: null, department: "General", doc_type: "webpage",
  publication_date: null, status: "indexed", error: null, chunk_count: 3, page_count: null, last_indexed: "2026-11-01T00:00:00Z", created_at: "2026-11-01T00:00:00Z", ...o,
});

const analytics = (o: Partial<Analytics> = {}): Analytics => ({
  total_questions: 4, by_category: { Attendance: 2, Hostel: 1, General: 1 }, by_status: { answered: 2 },
  retrieval_success_rate: 0.5, unsupported_rate: 0.25, out_of_scope_rate: 0.25, citation_coverage: 1,
  feedback_total: 2, feedback_helpful: 1, feedback_not_helpful: 1, helpful_rate: 0.5, documents_indexed: 8, documents_failed: 7, ...o,
});

async function signIn(pass = "pw") {
  await userEvent.type(screen.getByLabelText("Username"), "admin");
  await userEvent.type(screen.getByLabelText("Password"), pass);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("feedback", () => {
  it("posts helpful / not helpful, and a second vote replaces the first", async () => {
    const calls = mockApi({ "POST /feedback": () => ({ json: {} }) });
    render(<FeedbackButtons messageId={42} initial={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Helpful" }));
    expect(await screen.findByText("Thanks for the feedback.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Not Helpful" }));
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls.map((c) => c.body)).toEqual([{ message_id: 42, helpful: true }, { message_id: 42, helpful: false }]);
    expect(screen.getByRole("button", { name: "Not Helpful" })).toHaveAttribute("aria-pressed", "true");
  });

  it("rolls back and reports a failed save", async () => {
    mockApi({ "POST /feedback": () => ({ status: 500 }) });
    render(<FeedbackButtons messageId={1} initial={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Helpful" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't save your feedback");
    expect(screen.getByRole("button", { name: "Helpful" })).toHaveAttribute("aria-pressed", "false");
  });

  it("shows an existing vote for reopened conversations", () => {
    render(<FeedbackButtons messageId={1} initial={true} />);
    expect(screen.getByRole("button", { name: "Helpful" })).toHaveAttribute("aria-pressed", "true");
  });
});

describe("knowledge base", () => {
  it("filters by search, department and type, and reports counts", async () => {
    mockApi({ "GET /documents": () => ({ json: [
      doc({ id: 1, title: "Exam Dept page", department: "Examination Department" }),
      doc({ id: 2, title: "Attendance Notice", department: "Registrar Office", doc_type: "pdf" }),
      doc({ id: 3, title: "Hostel Rules", department: "Hostel Office", doc_type: "txt", source_url: null, status: "failed", error: "No text" }),
    ] }) });
    render(<KnowledgeBase />);
    expect(await screen.findByText("Showing 3 of 3 documents")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Search documents"), "attendance");
    expect(screen.getByText("Showing 1 of 3 documents")).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Search documents"));
    await userEvent.selectOptions(screen.getByLabelText("Filter by department"), "Hostel Office");
    expect(screen.getByText("Hostel Rules")).toBeInTheDocument();
    expect(screen.getByText("No text")).toBeInTheDocument();
    expect(screen.queryByText("Attendance Notice")).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Filter by type"), "pdf");
    expect(screen.getByText("No documents match these filters.")).toBeInTheDocument();
  });

  it("shows an empty state and an error state", async () => {
    mockApi({ "GET /documents": () => ({ json: [] }) });
    const { unmount } = render(<KnowledgeBase />);
    expect(await screen.findByText(/No documents have been indexed yet/)).toBeInTheDocument();
    unmount();
    mockApi({ "GET /documents": () => ({ status: 500, json: { detail: "boom" } }) });
    render(<KnowledgeBase />);
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });
});

describe("admin", () => {
  it("shows no management controls until credentials are verified, and rejects bad ones", async () => {
    const calls = mockApi({ "GET /admin/verify": (r) => (r.auth ? { status: 401, json: { detail: "Invalid admin credentials." } } : { status: 401 }) });
    render(<AdminPage />);
    expect(screen.queryByText("Upload a document")).not.toBeInTheDocument();
    await signIn("wrong");
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password.");
    expect(screen.queryByText("Upload a document")).not.toBeInTheDocument();
    expect(calls[0].auth).toMatch(/^Basic /);
    expect(calls.some((c) => c.key.includes("/documents") && c.key !== "GET /documents")).toBe(false);
  });

  it("explains when admin is not configured on the server", async () => {
    mockApi({ "GET /admin/verify": () => ({ status: 503, json: { detail: "Admin access is not configured." } }) });
    render(<AdminPage />);
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Admin access is not configured.");
  });

  const okRoutes = (extra: Record<string, (r: Req) => Reply> = {}) => ({
    "GET /admin/verify": () => ({ json: { ok: true } }),
    "GET /documents": () => ({ json: [doc({ id: 5, title: "Registrar page" }), doc({ id: 6, title: "Broken scan", status: "failed", error: "PDF contains no extractable text", source_url: null })] }),
    ...extra,
  });

  it("lists documents with failures surfaced, deletes only after confirmation, sending credentials", async () => {
    const calls = mockApi(okRoutes({ "DELETE /documents/5": () => ({ status: 204 }) }));
    render(<AdminPage />);
    await signIn();
    expect(await screen.findByText("Upload a document")).toBeInTheDocument();
    const failed = screen.getByRole("region", { name: "Failed documents" });
    expect(failed).toHaveTextContent("Broken scan: PDF contains no extractable text");
    expect(screen.queryByRole("button", { name: "Re-index Broken scan" })).not.toBeInTheDocument(); // uploads can't be re-fetched

    await userEvent.click(screen.getByRole("button", { name: "Delete Registrar page" }));
    expect(calls.some((c) => c.key === "DELETE /documents/5")).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Confirm delete Registrar page" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /documents/5")).toBe(true));
    expect(calls.find((c) => c.key === "DELETE /documents/5")!.auth).toMatch(/^Basic /);
    expect(await screen.findByText("Deleted “Registrar page”.")).toBeInTheDocument();
  });

  it("re-indexes a webpage document", async () => {
    const calls = mockApi(okRoutes({ "POST /documents/5/reindex": () => ({ json: doc({ id: 5, title: "Registrar page" }) }) }));
    render(<AdminPage />);
    await signIn();
    await userEvent.click(await screen.findByRole("button", { name: "Re-index Registrar page" }));
    expect(await screen.findByText(/Re-indexed “Registrar page”/)).toBeInTheDocument();
    expect(calls.some((c) => c.key === "POST /documents/5/reindex")).toBe(true);
  });

  it("uploads a file as multipart and ingests URLs, showing per-URL errors", async () => {
    const calls = mockApi(okRoutes({
      "POST /documents/upload": () => ({ json: doc({ id: 9, title: "Policy" }) }),
      "POST /documents/ingest": () => ({ json: { documents: [doc({ id: 10 })], errors: ["https://x/y.pdf: PDF contains no extractable text"] } }),
    }));
    render(<AdminPage />);
    await signIn();
    await userEvent.upload(await screen.findByLabelText("Document file"), new File(["hello"], "policy.txt", { type: "text/plain" }));
    await userEvent.click(screen.getByRole("button", { name: /Upload & index/ }));
    expect(await screen.findByText(/Uploaded “Policy”/)).toBeInTheDocument();
    expect(calls.find((c) => c.key === "POST /documents/upload")!.isForm).toBe(true);

    await userEvent.type(screen.getByLabelText("URLs, one per line"), "https://www.bennett.edu.in/a/{Enter}https://www.bennett.edu.in/b/");
    await userEvent.click(screen.getByLabelText(/Also index linked PDFs/));
    await userEvent.click(screen.getByRole("button", { name: /Fetch & index/ }));
    const errs = await screen.findByRole("region", { name: "Ingestion errors" });
    expect(errs).toHaveTextContent("no extractable text");
    expect(calls.find((c) => c.key === "POST /documents/ingest")!.body).toEqual({ urls: ["https://www.bennett.edu.in/a/", "https://www.bennett.edu.in/b/"], follow_pdfs: true, max_pdfs: 10 });
  });

  it("drops back to sign-in if credentials stop being valid", async () => {
    mockApi(okRoutes({ "DELETE /documents/5": () => ({ status: 401, json: { detail: "Invalid admin credentials." } }) }));
    render(<AdminPage />);
    await signIn();
    await userEvent.click(await screen.findByRole("button", { name: "Delete Registrar page" }));
    await userEvent.click(screen.getByRole("button", { name: "Confirm delete Registrar page" }));
    expect(await screen.findByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
  });

  it("renders analytics from the API, with em-dashes instead of fake zeros when empty", async () => {
    mockApi(okRoutes({ "GET /analytics": () => ({ json: analytics() }) }));
    const { unmount } = render(<AdminPage />);
    await signIn();
    await userEvent.click(await screen.findByRole("tab", { name: "Evaluation dashboard" }));
    expect(await screen.findByText("Total questions")).toBeInTheDocument();
    const tile = screen.getByText("Successful retrieval").parentElement!;
    expect(within(tile).getByText("50.0%")).toBeInTheDocument();
    expect(screen.getByText("Citation coverage").parentElement).toHaveTextContent("100.0%");
    expect(within(screen.getByRole("region", { name: "Questions by category" })).getByText("Attendance")).toBeInTheDocument();
    unmount();

    mockApi(okRoutes({ "GET /analytics": () => ({ json: analytics({ total_questions: 0, by_category: {}, retrieval_success_rate: null, unsupported_rate: null, out_of_scope_rate: null, citation_coverage: null, helpful_rate: null, feedback_total: 0, feedback_helpful: 0, feedback_not_helpful: 0 }) }) }));
    render(<AdminPage />);
    await signIn();
    await userEvent.click(await screen.findByRole("tab", { name: "Evaluation dashboard" }));
    expect(await screen.findByText(/No questions have been asked yet/)).toBeInTheDocument();
    expect(screen.getByText("Successful retrieval").parentElement).toHaveTextContent("—");
    expect(screen.queryByText("0.0%")).not.toBeInTheDocument();
  });
});
