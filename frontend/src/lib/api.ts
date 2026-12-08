import axios from "axios";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("placement_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

export interface RetrievedChunk {
  chunk_id: string;
  source_doc: string;
  page: number;
  rerank_score: number;
  snippet: string;
}

export interface AgentResponse {
  query: string;
  selected_tool: "SQL_TOOL" | "RAG_TOOL" | "HYBRID_TOOL";
  answer: string;
  generated_sql?: string | null;
  sql_success?: boolean | null;
  sql_row_count: number;
  cache_hit: boolean;
  latency_sec: number;
  retrieved_chunks: RetrievedChunk[];
}

export interface AnnouncementItem {
  id: number;
  title: string;
  message: string;
  category: string;
  is_pinned: boolean;
  created_at: string;
}

export interface CampusStats {
  total_companies: number;
  highest_ctc_lpa: number;
  average_ctc_lpa: number;
  super_dream_drives: number;
}