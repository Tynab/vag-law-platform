export type User = { id: string; email: string; full_name: string; is_active: boolean; created_at: string };
export type AuthResponse = { access_token: string; token_type: string; user: User };
export type DocumentItem = {
  id: string; filename: string; content_type: string; size_bytes: number;
  status: "uploaded" | "processing" | "ready" | "failed";
  page_count: number; chunk_count: number; error_message?: string; created_at: string; updated_at: string;
  title?: string; document_number?: string; document_type?: string; issuing_authority?: string;
  issued_date?: string; effective_date?: string; expiry_date?: string;
  legal_status: "unknown" | "draft" | "effective" | "partially_effective" | "expired" | "repealed";
  legal_status_verified_at?: string; legal_status_verified_by_id?: string;
  jurisdiction: string; practice_area?: string; matter_reference?: string;
  confidentiality: "public" | "internal" | "confidential" | "privileged"; source_url?: string;
};
export type QuerySource = {
  document_id: string; filename: string; page_number: number; label: string; citation: string;
  document_number?: string; article?: string; clause?: string; point?: string;
  legal_status: string; score: number; image_url?: string;
};
export type QueryResponse = {
  id: string; answer: string; key_points: string[]; legal_basis: string[];
  sources: QuerySource[]; uncertainties: string[]; disclaimer: string;
  as_of_date: string; latency_ms: number;
};
export type Activity = { id: string; action: string; resource_type: string; resource_id?: string; details: Record<string, unknown>; created_at: string };
export type Stats = { total_documents: number; ready_documents: number; processing_documents: number; failed_documents: number; total_pages: number; total_chunks: number; total_queries: number };
