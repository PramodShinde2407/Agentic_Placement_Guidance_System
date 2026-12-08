# backend/service/rag_service.py
import os
import time
import pymupdf as fitz  # PyMuPDF
import faiss
import numpy as np
from typing import List, Dict, Optional
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer, CrossEncoder
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

load_dotenv()


class PlacementRAGService:
    def __init__(
        self,
        index_dir: str = "data/faiss_store",
        embed_model_name: str = "all-MiniLM-L6-v2",
        rerank_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        cache_threshold: float = 0.80
    ):
        self.index_dir = index_dir
        self.cache_threshold = cache_threshold
        self.embed_model_name = embed_model_name
        self.rerank_model_name = rerank_model_name

        self._embedder = None
        self._reranker = None
        self._llm = None
        self.dimension = 384  # Dimension for all-MiniLM-L6-v2

        self.index = faiss.IndexFlatIP(self.dimension)
        self.chunks_metadata: List[Dict] = []
        self.cache_vectors: List[np.ndarray] = []
        self.cache_entries: List[Dict] = []
        self.load_index()

    @property
    def embedder(self):
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.embed_model_name)
        return self._embedder

    @property
    def reranker(self):
        if self._reranker is None:
            self._reranker = CrossEncoder(self.rerank_model_name)
        return self._reranker

    @property
    def llm(self):
        if self._llm is None:
            api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            self._llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                google_api_key=api_key,
                temperature=0.0
            )
        return self._llm

    def ingest_pdfs(self, pdf_paths: List[str], window_size: int = 1) -> int:
        """Parses PDFs with PyMuPDF and builds a 3-sentence window FAISS index."""
        all_center_sentences = []
        new_records = []

        for path in pdf_paths:
            if not os.path.exists(path):
                continue
            doc = fitz.open(path)
            doc_name = os.path.basename(path)
            doc_sentences = []

            for page_num, page in enumerate(doc):
                raw_text = page.get_text("text").strip()
                sents = [
                    s.strip()
                    for line in raw_text.splitlines()
                    for s in line.split(". ")
                    if len(s.strip()) > 15
                ]
                for s in sents:
                    doc_sentences.append((s, doc_name, page_num + 1))

            for idx, (sent, d_name, p_num) in enumerate(doc_sentences):
                start = max(0, idx - window_size)
                end = min(len(doc_sentences), idx + window_size + 1)
                window_context = ". ".join([x[0] for x in doc_sentences[start:end]]) + "."

                all_center_sentences.append(sent)
                new_records.append({
                    "chunk_id": f"{d_name}_p{p_num}_c{idx}",
                    "source_doc": d_name,
                    "page": p_num,
                    "center_sentence": sent,
                    "window_text": window_context
                })

        if not all_center_sentences:
            return 0

        # Reset index before adding fresh embeddings so re-ingestion doesn't duplicate chunks
        self.index = faiss.IndexFlatIP(self.dimension)
        self.chunks_metadata = []

        embeddings = self.embedder.encode(all_center_sentences, normalize_embeddings=True, convert_to_numpy=True)
        self.index.add(embeddings.astype(np.float32))
        self.chunks_metadata.extend(new_records)
        self.save_index()
        return len(new_records)

    def _check_semantic_cache(self, cache_vec: np.ndarray, threshold: float) -> Optional[Dict]:
        if not self.cache_vectors:
            return None
        matrix = np.vstack(self.cache_vectors)
        similarities = np.dot(matrix, cache_vec.T).flatten()
        best_idx = int(np.argmax(similarities))
        if similarities[best_idx] >= threshold:
            return self.cache_entries[best_idx]
        return None

    def answer_query(
        self,
        query: str,
        student_context: str = "",
        top_k: int = 3,
        use_cache: bool = True,
        cache_threshold: float = 0.72
    ) -> Dict:
        t0 = time.perf_counter()
        cache_vec = self.embedder.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)

        # 1. Semantic Cache Lookup
        if use_cache:
            cached = self._check_semantic_cache(cache_vec, cache_threshold)
            if cached:
                return {
                    "query": query,
                    "answer": cached["answer"],
                    "cache_hit": True,
                    "latency_sec": round(time.perf_counter() - t0, 4),
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "retrieved_chunks": cached["retrieved_chunks"]
                }

        # 2. FAISS Vector Retrieval + Cross-Encoder Reranking
        if self.index.ntotal == 0:
            return {
                "query": query,
                "answer": "Knowledge base is currently empty. Please ingest placement documents first.",
                "cache_hit": False,
                "latency_sec": round(time.perf_counter() - t0, 4),
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "retrieved_chunks": []
            }

        initial_k = min(25, self.index.ntotal)
        _, indices = self.index.search(cache_vec, initial_k)
        candidates = [self.chunks_metadata[idx] for idx in indices[0] if idx != -1]

        pairs = [[query, c["window_text"]] for c in candidates]
        rerank_scores = self.reranker.predict(pairs)
        for cand, score in zip(candidates, rerank_scores):
            cand["rerank_score"] = float(score)

        top_chunks = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)[:top_k]

        # 3. Grounded LLM Synthesis
        context_block = "\n\n".join(
            [f"[{c['chunk_id']}] ({c['source_doc']}, p.{c['page']}): {c['window_text']}" for c in top_chunks]
        )
        system_prompt = (
            "You are an institutional Campus Placement Guidance Mentor. "
            "Answer the student's question strictly using ONLY the provided placement documents. "
            "Cite the source document name when stating company rules, packages, or interview patterns. "
            "If the answer is not present in the context, explicitly state that the records do not contain that information."
        )
        user_prompt = f"Student Profile: {student_context}\n\nContext Documents:\n{context_block}\n\nQuestion: {query}"

        response = self.llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ])

        if isinstance(response.content, list):
            answer_text = " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in response.content
            ).strip()
        else:
            answer_text = str(response.content).strip()

        usage = response.usage_metadata or {}
        prompt_tokens = usage.get("input_tokens", 0)
        completion_tokens = usage.get("output_tokens", 0)

        formatted_chunks = [
            {
                "chunk_id": c["chunk_id"],
                "source_doc": c["source_doc"],
                "page": c["page"],
                "rerank_score": round(c["rerank_score"], 4),
                "snippet": c["window_text"]
            }
            for c in top_chunks
        ]

        result = {
            "query": query,
            "answer": answer_text,
            "cache_hit": False,
            "latency_sec": round(time.perf_counter() - t0, 4),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "retrieved_chunks": formatted_chunks
        }

        # 4. Commit to Semantic Cache
        if use_cache:
            self.cache_vectors.append(cache_vec[0])
            self.cache_entries.append({
                "answer": answer_text,
                "retrieved_chunks": formatted_chunks
            })

        return result

    def save_index(self):
        os.makedirs(self.index_dir, exist_ok=True)
        faiss.write_index(self.index, os.path.join(self.index_dir, "placement.index"))
        np.save(os.path.join(self.index_dir, "metadata.npy"), np.array(self.chunks_metadata, dtype=object))

    def load_index(self):
        idx_path = os.path.join(self.index_dir, "placement.index")
        meta_path = os.path.join(self.index_dir, "metadata.npy")
        if os.path.exists(idx_path) and os.path.exists(meta_path):
            self.index = faiss.read_index(idx_path)
            self.chunks_metadata = np.load(meta_path, allow_pickle=True).tolist()


# Singleton instance for FastAPI route dependency
rag_service = PlacementRAGService()