from datetime import date, timedelta
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.models.user import User
from app.models.face_profile import FaceProfile
from app.models.attendance import AttendanceRecord
from app.models.admin import Admin
from app.schemas.dashboard import (
    DashboardStatsResponse,
    DashboardOverviewResponse,
    AttendanceTrendDay,
)
from app.schemas.attendance import AttendanceResponse
from app.services.attendance_service import attendance_service
from app.api.v1.auth import get_current_admin
from app.core.config import settings

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Returns real-time attendance and user statistics scoped to the active administrator."""
    today_date, _ = attendance_service.get_current_jakarta_time()

    total_users = (
        db.query(func.count(User.id))
        .filter(User.admin_id == current_admin.id)
        .scalar()
        or 0
    )
    active_users = (
        db.query(func.count(User.id))
        .filter(User.admin_id == current_admin.id, User.is_active == True)
        .scalar()
        or 0
    )
    registered_faces = (
        db.query(func.count(FaceProfile.id))
        .join(User, FaceProfile.user_id == User.id)
        .filter(User.admin_id == current_admin.id)
        .scalar()
        or 0
    )

    # Number of active users who have an attendance record for today (PRESENT, ON_TIME, TOLERATED, or LATE)
    present_today = (
        db.query(func.count(func.distinct(AttendanceRecord.user_id)))
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(
            User.admin_id == current_admin.id,
            AttendanceRecord.attendance_date == today_date,
            User.is_active == True,
            AttendanceRecord.status.in_(["PRESENT", "ON_TIME", "TOLERATED", "LATE"]),
        )
        .scalar()
        or 0
    )

    on_time_today = (
        db.query(func.count(func.distinct(AttendanceRecord.user_id)))
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(
            User.admin_id == current_admin.id,
            AttendanceRecord.attendance_date == today_date,
            User.is_active == True,
            AttendanceRecord.status.in_(["ON_TIME", "PRESENT"]),
        )
        .scalar()
        or 0
    )

    tolerated_today = (
        db.query(func.count(func.distinct(AttendanceRecord.user_id)))
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(
            User.admin_id == current_admin.id,
            AttendanceRecord.attendance_date == today_date,
            User.is_active == True,
            AttendanceRecord.status == "TOLERATED",
        )
        .scalar()
        or 0
    )

    late_today = (
        db.query(func.count(func.distinct(AttendanceRecord.user_id)))
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(
            User.admin_id == current_admin.id,
            AttendanceRecord.attendance_date == today_date,
            User.is_active == True,
            AttendanceRecord.status == "LATE",
        )
        .scalar()
        or 0
    )

    absent_today = max(0, active_users - present_today)
    attendance_rate = round((present_today / active_users * 100.0), 1) if active_users > 0 else 0.0

    return DashboardStatsResponse(
        total_users=total_users,
        active_users=active_users,
        registered_faces=registered_faces,
        present_today=present_today,
        on_time_today=on_time_today,
        tolerated_today=tolerated_today,
        late_today=late_today,
        absent_today=absent_today,
        attendance_rate=attendance_rate,
        current_date=today_date.isoformat(),
        timezone=settings.TIMEZONE,
    )


@router.get("/recent-attendance", response_model=List[AttendanceResponse])
def get_recent_attendance(
    limit: int = 10,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Retrieves the most recent attendance records scoped to the active administrator."""
    records = (
        db.query(AttendanceRecord, User)
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(User.admin_id == current_admin.id)
        .order_by(AttendanceRecord.check_in_at.desc())
        .limit(limit)
        .all()
    )

    items = []
    for record, user in records:
        items.append(
            AttendanceResponse(
                id=record.id,
                user_id=record.user_id,
                identity_number=user.identity_number,
                user_name=user.full_name,
                department=user.department,
                attendance_date=record.attendance_date,
                check_in_at=record.check_in_at,
                check_out_at=record.check_out_at,
                attendance_type=record.attendance_type or "CHECK_IN",
                session_code=record.session_code,
                status=record.status,
                verification_method=record.verification_method,
                confidence_score=record.confidence_score,
                notes=record.notes,
            )
        )
    return items


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Comprehensive dashboard summary: KPI stats, 7-day trend, and recent attendance entries."""
    stats = get_dashboard_stats(db=db, current_admin=current_admin)
    recent = get_recent_attendance(limit=7, db=db, current_admin=current_admin)

    today_date, _ = attendance_service.get_current_jakarta_time()
    trend: List[AttendanceTrendDay] = []

    # Compute 7-day history trend scoped to current_admin
    for i in range(6, -1, -1):
        day_date = today_date - timedelta(days=i)
        day_present = (
            db.query(func.count(func.distinct(AttendanceRecord.user_id)))
            .join(User, AttendanceRecord.user_id == User.id)
            .filter(
                User.admin_id == current_admin.id,
                AttendanceRecord.attendance_date == day_date,
                AttendanceRecord.status.in_(["PRESENT", "ON_TIME", "TOLERATED", "LATE"]),
            )
            .scalar()
            or 0
        )
        trend.append(
            AttendanceTrendDay(
                date=day_date.strftime("%a, %b %d"),
                present_count=day_present,
                total_users=stats.active_users,
            )
        )

    return DashboardOverviewResponse(
        stats=stats,
        trend=trend,
        recent_attendance=recent,
    )
