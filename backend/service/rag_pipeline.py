# backend/services/rag_pipeline.py
import os
import time
import fitz  # PyMuPDF
import faiss
import numpy as np
from typing import List, Dict, Tuple
from sentence_transformers import SentenceTransformer, CrossEncoder

class PlacementFAISSPipeline:
    def __init__(
        self,
        embed_model_name: str = "all-mpnet-base-v2",
        rerank_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        index_dir: str = "faiss_store",
        window_size: int = 1  # +/- 1 surrounding sentence = 3-sentence window
    ):
        self.embedder = SentenceTransformer(embed_model_name)
        self.reranker = CrossEncoder(rerank_model_name)
        self.index_dir = index_dir
        self.window_size = window_size
        self.dimension = self.embedder.get_sentence_embedding_dimension()
        
        self.index = faiss.IndexFlatIP(self.dimension)  # Inner product on normalized vectors = Cosine
        self.chunks_metadata: List[Dict] = []

    def ingest_pdfs(self, pdf_paths: List[str]) -> int:
        """Extracts sentences via PyMuPDF, builds sentence windows, and indexes in FAISS."""
        all_sentences = []
        raw_records = []

        for path in pdf_paths:
            doc = fitz.open(path)
            doc_name = os.path.basename(path)
            doc_sentences = []
            for page_num, page in enumerate(doc):
                text = page.get_text("text").strip()
                # Basic sentence splitting
                sents = [s.strip() for s in text.replace("\n", " ").split(". ") if len(s.strip()) > 20]
                for s in sents:
                    doc_sentences.append((s, doc_name, page_num + 1))

            # Construct Sentence-Window chunks (ARAGOG [14] strategy)
            for idx, (sent, d_name, p_num) in enumerate(doc_sentences):
                start = max(0, idx - self.window_size)
                end = min(len(doc_sentences), idx + self.window_size + 1)
                window_context = ". ".join([x[0] for x in doc_sentences[start:end]]) + "."
                
                all_sentences.append(sent)  # Embed the precise center sentence
                raw_records.append({
                    "chunk_id": f"{d_name}_p{p_num}_c{idx}",
                    "source_doc": d_name,
                    "page": p_num,
                    "center_sentence": sent,
                    "window_text": window_context
                })

        if not all_sentences:
            return 0

        embeddings = self.embedder.encode(all_sentences, normalize_embeddings=True, convert_to_numpy=True)
        self.index.add(embeddings.astype(np.float32))
        self.chunks_metadata.extend(raw_records)
        self.save_index()
        return len(raw_records)

    def retrieve_and_rerank(self, query: str, initial_k: int = 15, top_n: int = 3) -> Tuple[List[Dict], float]:
        """Retrieves top_k via FAISS and reranks to top_n via Cross-Encoder."""
        t0 = time.perf_counter()
        q_vec = self.embedder.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
        
        scores, indices = self.index.search(q_vec, min(initial_k, len(self.chunks_metadata)))
        candidates = []
        for idx in indices[0]:
            if idx != -1:
                candidates.append(self.chunks_metadata[idx])

        if not candidates:
            return [], time.perf_counter() - t0

        # Cross-Encoder Reranking
        pairs = [[query, c["window_text"]] for c in candidates]
        rerank_scores = self.reranker.predict(pairs)
        
        for cand, r_score in zip(candidates, rerank_scores):
            cand["rerank_score"] = float(r_score)

        ranked_results = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)[:top_n]
        latency = time.perf_counter() - t0
        return ranked_results, latency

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