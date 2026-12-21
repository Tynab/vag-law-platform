export type User = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
};
/** The proxy keeps the access token in an httpOnly cookie and strips it from the body. */
export type AuthResponse = { token_type: string; user: User };
export type DocumentItem = {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: "uploaded" | "processing" | "ready" | "failed" | "deleting";
  /** Pending but no progress for a while (worker restarted): can be reprocessed or deleted. */
  stale: boolean;
  page_count: number;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  title: string | null;
  document_number: string | null;
  document_type: string | null;
  issuing_authority: string | null;
  issued_date: string | null;
  effective_date: string | null;
  expiry_date: string | null;
  legal_status: "unknown" | "draft" | "effective" | "partially_effective" | "expired" | "repealed";
  legal_status_verified_at: string | null;
  legal_status_verified_by_id: string | null;
  jurisdiction: string;
  practice_area: string | null;
  matter_reference: string | null;
  confidentiality: "public" | "internal" | "confidential" | "privileged";
  source_url: string | null;
};
export type QuerySource = {
  document_id: string;
  filename: string;
  page_number: number;
  label: string;
  citation: string;
  document_number?: string | null;
  article?: string | null;
  clause?: string | null;
  point?: string | null;
  legal_status: string;
  score: number;
  semantic_score?: number | null;
  image_url?: string | null;
};
export type QueryResponse = {
  id: string;
  answer: string;
  key_points: string[];
  legal_basis: string[];
  sources: QuerySource[];
  uncertainties: string[];
  disclaimer: string;
  as_of_date: string;
  latency_ms: number;
};
export type Activity = {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
};
export type QueryHistoryItem = {
  id: string;
  question: string;
  answer: string;
  sources: QuerySource[];
  uncertainties: string[];
  key_points: string[];
  legal_basis: string[];
  disclaimer: string;
  latency_ms: number;
  created_at: string;
};
export type Stats = {
  total_documents: number;
  ready_documents: number;
  processing_documents: number;
  failed_documents: number;
  total_pages: number;
  total_chunks: number;
  total_queries: number;
};
