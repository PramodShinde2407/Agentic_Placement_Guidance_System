# backend/routes/guidance.py
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import shutil
from backend.schemas.guidance import AgentQueryResponse
from backend.service.agent_orchestrator import hybrid_agent

from backend.database.dependencies import get_db, get_current_user
from backend.models.user import User
from backend.schemas.guidance import (
    RetrievedChunkInfo,
    SkillGapResponse,
    GuidanceQueryRequest,
    GuidanceQueryResponse
)
from backend.service import student as student_service
from backend.service.rag_service import rag_service
from pydantic import BaseModel

router = APIRouter(
    prefix="/guidance",
    tags=["Guidance"],
    
)

@router.get("/skill-gap", response_model=SkillGapResponse)
def get_my_skill_gap(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    student = student_service.get_student_by_user_id(db, current_user.id)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student_service.get_skill_gap(db, student.id)

@router.post("/ask", response_model=GuidanceQueryResponse)
def ask_placement_mentor(
    payload: GuidanceQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    student = student_service.get_student_by_user_id(db, current_user.id)
    student_ctx = ""
    if student:
        student_ctx = f"Branch: {getattr(student, 'branch', 'N/A')}, CGPA: {getattr(student, 'cgpa', 'N/A')}"

    return rag_service.answer_query(
        query=payload.query,
        student_context=student_ctx,
        top_k=payload.top_k,
        use_cache=payload.use_cache,
        cache_threshold=payload.cache_threshold
    )

@router.post("/ingest-docs")
def upload_placement_documents(
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user)
):
    os.makedirs("data/raw_pdfs", exist_ok=True)
    saved_paths = []
    for file in files:
        dest = os.path.join("data/raw_pdfs", file.filename)
        with open(dest, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        saved_paths.append(dest)

    indexed_count = rag_service.ingest_pdfs(saved_paths)
    return {"status": "success", "chunks_indexed": indexed_count}

@router.post("/agent-ask", response_model=AgentQueryResponse)
def ask_hybrid_placement_agent(
    payload: GuidanceQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    student = student_service.get_student_by_user_id(db, current_user.id)
    student_id = student.id if student else None
    student_ctx = ""
    if student:
        student_ctx = f"Branch: {getattr(student, 'branch', 'N/A')}, CGPA: {getattr(student, 'cgpa', 'N/A')}"

    return hybrid_agent.run(
        query=payload.query,
        student_id=student_id,
        student_context=student_ctx,
        top_k=payload.top_k,
        use_cache=payload.use_cache,
        cache_threshold=payload.cache_threshold
    )

class RoadmapRequest(BaseModel):
    target_role: str = "SDE-1 / Product Backend"
    resume_summary: str = ""
    current_skills: str = ""

@router.post("/career-roadmap")
def generate_personalized_roadmap(
    payload: RoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generates a personalized resume audit and 4-week placement roadmap grounded in campus guidelines."""
    student = student_service.get_student_by_user_id(db, current_user.id)
    profile_str = (
        f"Branch: {getattr(student, 'branch', 'E&TC')}, "
        f"CGPA: {getattr(student, 'cgpa', 'N/A')}, "
        f"Active Backlogs: {getattr(student, 'active_backlog', False)}"
        if student else "Branch: Engineering Student"
    )

    prompt = (
        f"Create a personalized placement preparation roadmap and resume audit for this student:\n"
        f"- Student Profile: {profile_str}\n"
        f"- Target Role: {payload.target_role}\n"
        f"- Current Skills: {payload.current_skills or 'Not specified'}\n"
        f"- Resume / Project Highlights: {payload.resume_summary or 'Not provided'}\n\n"
        "Structure your response into 3 clear sections:\n"
        "1. **Eligibility & Profile Positioning** (based on their CGPA/branch against campus Super Dream/Dream cutoffs)\n"
        "2. **Resume & Project Action Items** (concrete bullet improvements using institutional resume guidelines)\n"
        "3. **4-Week Sprint Roadmap** (Week 1 to Week 4 milestones tailored to their target role)"
    )

    return rag_service.answer_query(
        query=prompt,
        student_context=profile_str,
        top_k=4,
        use_cache=False
    )