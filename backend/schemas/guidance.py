from pydantic import BaseModel,Field
from typing import Optional,List


class SkillGapResponse(BaseModel):
    student_id: int
    preferred_role_id: Optional[int]
    required_skill_ids: list[int]
    student_skill_ids: list[int]
    missing_skill_ids: list[int]

class GuidanceQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, examples=["What system design topics are asked in Oracle interviews?"])
    top_k: int = Field(default=3, ge=1, le=10)
    use_cache: bool = Field(default=True)
    cache_threshold: float = 0.80

class RetrievedChunkInfo(BaseModel):
    chunk_id: str
    source_doc: str
    page: int
    rerank_score: float
    snippet: str

class GuidanceQueryResponse(BaseModel):
    query: str
    answer: str
    cache_hit: bool
    latency_sec: float
    prompt_tokens: int
    completion_tokens: int
    retrieved_chunks: List[RetrievedChunkInfo]

class AgentQueryResponse(BaseModel):
    query: str
    selected_tool: str
    answer: str
    generated_sql: Optional[str] = None
    sql_success: Optional[bool] = None
    sql_row_count: int = 0
    cache_hit: bool
    latency_sec: float
    retrieved_chunks: List[RetrievedChunkInfo] = []

