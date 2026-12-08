# backend/routes/announcement.py
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.database.dependencies import get_db, get_current_user
from backend.models.announcement import Announcement
from backend.models.user import User


from backend.models.announcement import Announcement
from backend.models.user import User
 # Adjust import if named differently in your project

router = APIRouter(prefix="/announcements", tags=["Announcements & Campus Pulse"])


class AnnouncementCreate(BaseModel):
    title: str
    message: str
    category: str = "Drive Alert"
    is_pinned: bool = False


class AnnouncementOut(BaseModel):
    id: int
    title: str
    message: str
    category: str
    is_pinned: bool
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[AnnouncementOut])
def list_announcements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return (
        db.query(Announcement)
        .order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())
        .limit(30)
        .all()
    )


@router.post("/", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def broadcast_announcement(
    payload: AnnouncementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if getattr(current_user, "role", "student") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only TPO Admin accounts can broadcast common announcements."
        )
    item = Announcement(
        title=payload.title,
        message=payload.message,
        category=payload.category,
        is_pinned=payload.is_pinned,
        created_by=current_user.id
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/campus-stats")
def get_campus_placement_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Returns live college placement metrics from PostgreSQL for the Student & Admin hero strip."""
    companies_count = db.execute(text("SELECT COUNT(*) FROM companies")).scalar() or 0
    highest_ctc = db.execute(text("SELECT COALESCE(MAX(package_lpa), 0) FROM placements")).scalar() or 0
    avg_ctc = db.execute(text("SELECT COALESCE(ROUND(AVG(package_lpa)::numeric, 2), 0) FROM placements")).scalar() or 0
    super_dream_count = db.execute(
        text("SELECT COUNT(*) FROM placements WHERE placement_type ILIKE '%Super Dream%'")
    ).scalar() or 0

    return {
        "total_companies": int(companies_count),
        "highest_ctc_lpa": float(highest_ctc),
        "average_ctc_lpa": float(avg_ctc),
        "super_dream_drives": int(super_dream_count),
    }