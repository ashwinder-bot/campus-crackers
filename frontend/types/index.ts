export type Category =
  | "Academics" | "Examination" | "Fees & Finance" | "Hostel" | "Attendance"
  | "University Policies" | "Registrar" | "IT Support" | "General";

export type AnswerStatus = "answered" | "unsupported" | "out_of_scope" | "validation_failed";

export interface Citation {
  id: string;
  document_id: number | null;
  title: string;
  url: string | null;
  page: number | null;
  snippet: string;
  score: number;
}

export interface ChatResponse {
  conversation_id: number;
  message_id: number;
  answer: string;
  citations: Citation[];
  category: Category;
  status: AnswerStatus;
  top_score: number | null;
  prompt_version: string;
  warnings: string[];
}

export interface ChatMessage {
  /** local key; assistant messages also carry the server message id */
  key: string;
  role: "user" | "assistant";
  content: string;
  messageId?: number;
  status?: AnswerStatus;
  category?: string | null;
  citations?: Citation[];
  warnings?: string[];
  helpful?: boolean | null;
}

export interface ConversationSummary { id: number; title: string }
export interface ConversationDetail extends ConversationSummary {
  messages: {
    id: number; role: "user" | "assistant"; content: string; category: string | null;
    status: AnswerStatus | null; citations: Citation[] | null; warnings: string[] | null;
    helpful?: boolean | null;
  }[];
}

export interface DocumentInfo {
  id: number; title: string; source_url: string | null; filename: string | null;
  department: string; doc_type: string; publication_date: string | null;
  status: "pending" | "indexed" | "failed"; error: string | null; chunk_count: number;
  page_count: number | null; last_indexed: string | null; created_at: string;
}

export interface Analytics {
  total_questions: number;
  by_category: Record<string, number>;
  by_status: Record<string, number>;
  retrieval_success_rate: number | null;
  unsupported_rate: number | null;
  out_of_scope_rate: number | null;
  citation_coverage: number | null;
  feedback_total: number;
  feedback_helpful: number;
  feedback_not_helpful: number;
  helpful_rate: number | null;
  documents_indexed: number;
  documents_failed: number;
}

export interface IngestResult { documents: DocumentInfo[]; errors: string[] }
