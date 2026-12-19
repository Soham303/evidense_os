export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  bio?: string | null;
  role: string;
  status: string;
  created_at?: string | null;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  role: string;
  document_count: number;
  member_count: number;
  default_chunk_size: number;
  default_chunk_overlap: number;
  default_chunking_strategy: string;
}

export interface DocumentItem {
  id: string;
  workspace_id: string;
  original_filename: string;
  title: string;
  file_extension: string;
  file_size: number;
  document_type: string;
  status: string;
  page_count: number;
  word_count: number;
  chunk_count: number;
  entity_count: number;
  chunking_strategy: string;
  processing_duration_ms?: number | null;
  tags: string[];
  category?: string | null;
  error_message?: string | null;
  extracted_text?: string;
  created_at?: string | null;
}

export interface CollectionItem {
  id: string;
  workspace_id: string;
  name: string;
  description?: string | null;
  color: string;
  is_shared: boolean;
  document_count: number;
}

export interface SearchResult {
  chunk_id: string;
  document_id: string;
  document_title: string;
  original_filename: string;
  content: string;
  page_numbers: number[];
  section_title?: string | null;
  score: number;
  bm25_score: number;
  vector_score: number;
  rerank_score: number;
  tags: string[];
}

export interface Citation {
  id: string;
  citation_index: number;
  document_id: string | null;
  document_title: string;
  page_numbers: number[];
  excerpt: string;
  relevance_score: number;
  verified: boolean;
}

export interface MessageItem {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  grounded: boolean;
  insufficient_evidence: boolean;
  model?: string | null;
  latency_ms?: number | null;
  citations: Citation[];
  created_at?: string | null;
}

export interface ConversationItem {
  id: string;
  title: string;
  scope: string;
  message_count: number;
  model?: string;
  last_activity_at?: string | null;
  messages?: MessageItem[];
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("evidenceos_access_token");
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem("evidenceos_access_token", access);
  localStorage.setItem("evidenceos_refresh_token", refresh);
}

export function clearTokens() {
  localStorage.removeItem("evidenceos_access_token");
  localStorage.removeItem("evidenceos_refresh_token");
  localStorage.removeItem("evidenceos_workspace_id");
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(res.status, message);
  }

  const text = await res.text();
  return text ? (JSON.parse(text) as T) : ({} as T);
}
