# backend/service/agent_orchestrator.py
import os
import re
import time
from typing import Dict, Any, Optional
from sqlalchemy import text
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
import numpy as np

from backend.database.connection import engine
from backend.service.rag_service import rag_service

load_dotenv()

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|REPLACE|EXEC)\b",
    re.IGNORECASE
)

# Compact schema summary matching your 17 PostgreSQL models

def get_live_db_schema() -> str:
    """Introspects PostgreSQL columns AND foreign keys for accurate multi-table joins."""
    col_query = text("""
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position
    """)
    fk_query = text("""
        SELECT
            tc.table_name, kcu.column_name,
            ccu.table_name AS foreign_table, ccu.column_name AS foreign_column
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
            ON tc.constraint_name = kcu.constraint_name
        JOIN information_schema.constraint_column_usage AS ccu
            ON ccu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
    """)
    tables, fks = {}, []
    with engine.connect() as conn:
        for tbl, col, dtype in conn.execute(col_query):
            if tbl == "users" and "password" in col:
                continue
            tables.setdefault(tbl, []).append(f"{col} ({dtype})")
        for tbl, col, ftbl, fcol in conn.execute(fk_query):
            fks.append(f"  - {tbl}.{col} -> {ftbl}.{fcol}")

    lines = ["Live PostgreSQL Schema:"]
    for idx, (tbl, cols) in enumerate(tables.items(), 1):
        lines.append(f"{idx}. {tbl}: {', '.join(cols)}")
    if fks:
        lines.append("Foreign Keys:\n" + "\n".join(fks))
    return "\n".join(lines)


class HybridPlacementAgent:
    def __init__(self):
        self._llm = None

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

    def _extract_text(self, content: Any) -> str:
        if isinstance(content, list):
            return " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            ).strip()
        return str(content).strip()

    def route_query(self, query: str) -> str:
        """Classifies query into SQL_TOOL, RAG_TOOL, or HYBRID_TOOL."""
        system_msg = (
            "You are a routing classifier for a Campus Placement Guidance System. "
            "Classify the user query into exactly ONE of three labels:\n"
            "- SQL_TOOL: Queries asking for database counts ('how many'), aggregates (MAX, AVG), lists of companies/students/placements, or exact CGPA/backlog eligibility filtering.\n"
            "- RAG_TOOL: Queries asking for unstructured interview experiences, preparation advice, TPO policy rules, resume guidelines, or qualitative company brochure details.\n"
            "- HYBRID_TOOL: Queries requiring BOTH structured database lookup (e.g., student/company metrics or eligibility) AND unstructured policy/interview guidance.\n"
            "Output ONLY the exact label (SQL_TOOL, RAG_TOOL, or HYBRID_TOOL)."
        )
        resp = self.llm.invoke([
            SystemMessage(content=system_msg),
            HumanMessage(content=query)
        ])
        label = self._extract_text(resp.content).upper()
        for valid in ("HYBRID_TOOL", "SQL_TOOL", "RAG_TOOL"):
            if valid in label:
                return valid
        return "RAG_TOOL"

    def generate_and_execute_sql(self, query: str, student_id: Optional[int] = None) -> Dict[str, Any]:
        """Generates a read-only PostgreSQL SELECT query, validates safety, and executes it."""
        system_msg = (
            "You are a PostgreSQL expert. Convert the user question into a single valid, read-only PostgreSQL SELECT query.\n"
            f"{get_live_db_schema()}\n"
            "Rules:\n"
            "1. Output ONLY raw SQL (no markdown fences, no explanations).\n"
            "2. Use ONLY SELECT statements. Never modify data.\n"
            "3. Use ILIKE for case-insensitive text matching on company or branch names.\n"
            f"4. Current logged-in student_id is {student_id if student_id else 'NULL'}."
        )
        resp = self.llm.invoke([
            SystemMessage(content=system_msg),
            HumanMessage(content=query)
        ])
        raw_sql = self._extract_text(resp.content)
        clean_sql = re.sub(r"^```(?:sql)?|```$", "", raw_sql, flags=re.IGNORECASE | re.MULTILINE).strip()

        # Guardrail: Enforce strict read-only execution
        if not clean_sql.upper().startswith("SELECT") or FORBIDDEN_SQL_PATTERN.search(clean_sql):
            return {
                "sql": clean_sql,
                "success": False,
                "rows": [],
                "error": "Blocked unsafe or non-SELECT SQL statement."
            }

        try:
            with engine.connect() as conn:
                result = conn.execute(text(clean_sql))
                columns = list(result.keys())
                rows = [dict(zip(columns, row)) for row in result.fetchmany(25)]
            return {
                "sql": clean_sql,
                "success": True,
                "rows": rows,
                "error": None
            }
        except Exception as exc:
            return {
                "sql": clean_sql,
                "success": False,
                "rows": [],
                "error": str(exc)
            }

    def run(
        self,
        query: str,
        student_id: Optional[int] = None,
        student_context: str = "",
        top_k: int = 3,
        use_cache: bool = True,
        cache_threshold: float = 0.78
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        selected_tool = self.route_query(query)

        sql_info = {"sql": None, "success": None, "rows": [], "error": None}
        rag_info = {"retrieved_chunks": [], "cache_hit": False}

        # Path A: Pure RAG
        if selected_tool == "RAG_TOOL":
            rag_res = rag_service.answer_query(
                query=query,
                student_context=student_context,
                top_k=top_k,
                use_cache=use_cache,
                cache_threshold=cache_threshold
            )
            return {
                "query": query,
                "selected_tool": selected_tool,
                "answer": rag_res["answer"],
                "generated_sql": None,
                "sql_success": None,
                "sql_row_count": 0,
                "cache_hit": rag_res["cache_hit"],
                "latency_sec": round(time.perf_counter() - t0, 4),
                "retrieved_chunks": rag_res["retrieved_chunks"]
            }

        # Path B: Pure Text-to-SQL
        if selected_tool == "SQL_TOOL":
            sql_info = self.generate_and_execute_sql(query, student_id=student_id)
            synthesis_prompt = (
                f"Question: {query}\n"
                f"Executed SQL: {sql_info['sql']}\n"
                f"Database Result Rows: {sql_info['rows']}\n"
                f"Database Error (if any): {sql_info['error']}\n\n"
                "Provide a concise, accurate answer grounded strictly in the database result rows. "
                "If rows are empty, state clearly that no matching records were found in the database."
            )
            ans_resp = self.llm.invoke([HumanMessage(content=synthesis_prompt)])
            return {
                "query": query,
                "selected_tool": selected_tool,
                "answer": self._extract_text(ans_resp.content),
                "generated_sql": sql_info["sql"],
                "sql_success": sql_info["success"],
                "sql_row_count": len(sql_info["rows"]),
                "cache_hit": False,
                "latency_sec": round(time.perf_counter() - t0, 4),
                "retrieved_chunks": []
            }

        # Path C: Hybrid (Text-to-SQL + FAISS RAG Fusion)
        # Path C: Hybrid (Text-to-SQL + Direct FAISS Chunk Retrieval + Single-Pass Synthesis)
        sql_info = self.generate_and_execute_sql(query, student_id=student_id)

        top_chunks = []
        if rag_service.index.ntotal > 0:
            q_vec = rag_service.embedder.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
            _, indices = rag_service.index.search(q_vec, min(25, rag_service.index.ntotal))
            candidates = [rag_service.chunks_metadata[idx] for idx in indices[0] if idx != -1]
            scores = rag_service.reranker.predict([[query, c["window_text"]] for c in candidates])
            for cand, sc in zip(candidates, scores):
                cand["rerank_score"] = float(sc)
            ranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)[:top_k]
            top_chunks = [
                {
                    "chunk_id": c["chunk_id"],
                    "source_doc": c["source_doc"],
                    "page": c["page"],
                    "rerank_score": round(c["rerank_score"], 4),
                    "snippet": c["window_text"]
                }
                for c in ranked
            ]

        context_block = "\n".join(
            f"[{c['source_doc']}, p.{c['page']}]: {c['snippet']}" for c in top_chunks
        )
        hybrid_prompt = (
            "You are an institutional Campus Placement Guidance Agent. Synthesize a concise, accurate response using BOTH "
            "the structured PostgreSQL records and the retrieved placement document excerpts below.\n\n"
            f"Student Profile: {student_context}\n"
            f"Structured Database Rows ({sql_info['sql']}): {sql_info['rows']}\n"
            f"Retrieved Document Excerpts:\n{context_block}\n\n"
            f"Question: {query}"
        )
        ans_resp = self.llm.invoke([HumanMessage(content=hybrid_prompt)])
        return {
            "query": query,
            "selected_tool": selected_tool,
            "answer": self._extract_text(ans_resp.content),
            "generated_sql": sql_info["sql"],
            "sql_success": sql_info["success"],
            "sql_row_count": len(sql_info["rows"]),
            "cache_hit": False,
            "latency_sec": round(time.perf_counter() - t0, 4),
            "retrieved_chunks": top_chunks
        }

hybrid_agent = HybridPlacementAgent()