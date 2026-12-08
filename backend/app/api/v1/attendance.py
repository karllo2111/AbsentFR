import csv
import io
from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db.session import get_db
from app.models.user import User
from app.models.attendance import AttendanceRecord
from app.models.admin import Admin
from app.schemas.attendance import (
    AttendanceRecognizeRequest,
    AttendanceRecognizeResponse,
    ManualAttendanceRequest,
    AttendanceResponse,
    AttendanceListResponse,
)
from app.services.face_recognition import face_service
from app.services.attendance_service import attendance_service
from app.api.v1.auth import get_current_admin
from app.core.config import settings

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/recognize", response_model=AttendanceRecognizeResponse)
def recognize_and_record_attendance(
    req: AttendanceRecognizeRequest,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """
    Protected scanner endpoint for live face recognition attendance strictly scoped
    to the currently authenticated administrator's registered users and settings.
    """
    try:
        bgr_image = face_service.decode_base64_image(req.image)
    except ValueError as e:
        return AttendanceRecognizeResponse(
            success=False,
            status="INVALID_IMAGE",
            message=str(e),
            record=None,
            confidence_score=None,
        )

    session_code = req.session_code or attendance_service._get_admin_setting(
        db, current_admin.id, "default_session_code", settings.DEFAULT_SESSION_CODE
    )
    result = attendance_service.record_face_attendance(
        db=db,
        image_bgr=bgr_image,
        admin_id=current_admin.id,
        session_code=session_code,
        attendance_type=req.attendance_type or "CHECK_IN",
    )

    record_response = None
    if result.get("record"):
        r = result["record"]
        record_response = AttendanceResponse(
            id=r["id"],
            user_id=r["user_id"],
            identity_number=r["identity_number"],
            user_name=r["user_name"],
            department=r["department"],
            attendance_date=r["attendance_date"],
            check_in_at=r["check_in_at"],
            check_out_at=r.get("check_out_at"),
            attendance_type=r.get("attendance_type", "CHECK_IN"),
            session_code=r["session_code"],
            status=r["status"],
            verification_method=r["verification_method"],
            confidence_score=r["confidence_score"],
            notes=r["notes"],
        )

    return AttendanceRecognizeResponse(
        success=result["success"],
        status=result["status"],
        message=result["message"],
        record=record_response,
        confidence_score=result.get("confidence_score"),
        matched_user_name=result.get("matched_user_name"),
    )


@router.post("/manual-verify", response_model=AttendanceRecognizeResponse)
def record_manual_attendance(
    req: ManualAttendanceRequest,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Manual fallback attendance verification requiring authorized administrator approval."""
    result = attendance_service.record_manual_attendance(
        db=db,
        user_id=req.user_id,
        admin_id=current_admin.id,
        session_code=req.session_code or settings.DEFAULT_SESSION_CODE,
        attendance_type=req.attendance_type or "CHECK_IN",
        notes=req.notes or f"Manual override by admin '{current_admin.username}'",
    )

    record_response = None
    if result.get("record"):
        r = result["record"]
        record_response = AttendanceResponse(
            id=r["id"],
            user_id=r["user_id"],
            identity_number=r["identity_number"],
            user_name=r["user_name"],
            department=r["department"],
            attendance_date=r["attendance_date"],
            check_in_at=r["check_in_at"],
            check_out_at=r.get("check_out_at"),
            attendance_type=r.get("attendance_type", "CHECK_IN"),
            session_code=r["session_code"],
            status=r["status"],
            verification_method=r["verification_method"],
            confidence_score=r.get("confidence_score"),
            notes=r.get("notes"),
        )

    return AttendanceRecognizeResponse(
        success=result["success"],
        status=result["status"],
        message=result["message"],
        record=record_response,
        confidence_score=None,
        matched_user_name=record_response.user_name if record_response else None,
    )


@router.get("", response_model=AttendanceListResponse)
def list_attendance_records(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by user name or ID"),
    attendance_date: Optional[date] = Query(None, description="Filter specific date (YYYY-MM-DD)"),
    start_date: Optional[date] = Query(None, description="Start date range"),
    end_date: Optional[date] = Query(None, description="End date range"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (PRESENT, LATE)"),
    verification_method: Optional[str] = Query(None, description="Filter by method"),
    session_code: Optional[str] = Query(None, description="Filter by session"),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Lists attendance logs scoped to the active administrator with filtering, sorting, and pagination."""
    query = (
        db.query(AttendanceRecord, User)
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(User.admin_id == current_admin.id)
    )

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(search_filter),
                User.identity_number.ilike(search_filter),
            )
        )

    if attendance_date:
        query = query.filter(AttendanceRecord.attendance_date == attendance_date)
    else:
        if start_date:
            query = query.filter(AttendanceRecord.attendance_date >= start_date)
        if end_date:
            query = query.filter(AttendanceRecord.attendance_date <= end_date)

    if status_filter:
        query = query.filter(AttendanceRecord.status == status_filter)

    if verification_method:
        query = query.filter(AttendanceRecord.verification_method == verification_method)

    if session_code:
        query = query.filter(AttendanceRecord.session_code == session_code)

    total = query.count()
    records = (
        query.order_by(AttendanceRecord.check_in_at.desc())
        .offset((page - 1) * limit)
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

    return AttendanceListResponse(total=total, page=page, limit=limit, items=items)


@router.get("/export")
def export_attendance_csv(
    search: Optional[str] = Query(None),
    attendance_date: Optional[date] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    verification_method: Optional[str] = Query(None),
    session_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Exports attendance records scoped to the active administrator to a downloadable CSV spreadsheet."""
    query = (
        db.query(AttendanceRecord, User)
        .join(User, AttendanceRecord.user_id == User.id)
        .filter(User.admin_id == current_admin.id)
    )

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(search_filter),
                User.identity_number.ilike(search_filter),
            )
        )

    if attendance_date:
        query = query.filter(AttendanceRecord.attendance_date == attendance_date)
    else:
        if start_date:
            query = query.filter(AttendanceRecord.attendance_date >= start_date)
        if end_date:
            query = query.filter(AttendanceRecord.attendance_date <= end_date)

    if status_filter:
        query = query.filter(AttendanceRecord.status == status_filter)

    if verification_method:
        query = query.filter(AttendanceRecord.verification_method == verification_method)

    if session_code:
        query = query.filter(AttendanceRecord.session_code == session_code)

    records = query.order_by(AttendanceRecord.check_in_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Write CSV Header
    writer.writerow([
        "Record ID",
        "Identity Number",
        "Full Name",
        "Department",
        "Attendance Date",
        "Attendance Type",
        "Time",
        "Session Code",
        "Status",
        "Verification Method",
        "Confidence Score (Distance)",
        "Notes",
    ])

    for record, user in records:
        event_time = (record.check_out_at or record.check_in_at).strftime("%H:%M:%S")
        writer.writerow([
            record.id,
            user.identity_number,
            user.full_name,
            user.department or "-",
            record.attendance_date.isoformat(),
            record.attendance_type or "CHECK_IN",
            event_time,
            record.session_code,
            record.status,
            record.verification_method,
            f"{record.confidence_score:.4f}" if record.confidence_score is not None else "-",
            record.notes or "-",
        ])

    output.seek(0)
    filename = f"faceattend_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
