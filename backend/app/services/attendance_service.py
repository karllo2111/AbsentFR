from datetime import datetime, date
from typing import Optional, Dict, Any, Tuple
import pytz
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models.user import User
from app.models.face_profile import FaceProfile
from app.models.attendance import AttendanceRecord
from app.services.face_recognition import face_service


class AttendanceService:
    @staticmethod
    def get_current_jakarta_time() -> Tuple[date, datetime]:
        """Returns the current date and datetime converted to configured timezone (Asia/Jakarta)."""
        tz = pytz.timezone(settings.TIMEZONE)
        now_dt = datetime.now(tz)
        return now_dt.date(), now_dt.replace(tzinfo=None)

    @classmethod
    def _get_admin_setting(cls, db: Session, admin_id: Optional[int], key: str, default: str) -> str:
        from app.models.setting import SystemSetting

        query = db.query(SystemSetting).filter(SystemSetting.key == key)
        if admin_id is not None:
            query = query.filter(SystemSetting.admin_id == admin_id)
        item = query.first()
        return item.value.strip() if item and item.value else default

    @classmethod
    def calculate_attendance_status(
        cls,
        db: Session,
        check_in_dt: datetime,
        admin_id: Optional[int] = None,
    ) -> Tuple[str, str]:
        """
        Calculates whether check-in is ON_TIME, TOLERATED, or LATE based on the admin's
        configured work_start_time and late_tolerance_minutes.
        """
        work_start = cls._get_admin_setting(db, admin_id, "work_start_time", settings.WORK_START_TIME)
        tol_raw = cls._get_admin_setting(db, admin_id, "late_tolerance_minutes", str(settings.LATE_TOLERANCE_MINUTES))
        try:
            tolerance = int(tol_raw)
        except Exception:
            tolerance = settings.LATE_TOLERANCE_MINUTES

        try:
            sh, sm = map(int, work_start.split(":"))
        except Exception:
            sh, sm = 8, 0

        start_minutes = sh * 60 + sm
        cutoff_minutes = start_minutes + tolerance
        checkin_minutes = check_in_dt.hour * 60 + check_in_dt.minute

        if checkin_minutes <= start_minutes:
            return "ON_TIME", f"On Time (Check-in: {check_in_dt.strftime('%H:%M:%S')})"
        elif checkin_minutes <= cutoff_minutes:
            diff = checkin_minutes - start_minutes
            return "TOLERATED", f"Within Tolerance (+{diff}m grace, Max {tolerance}m)"
        else:
            diff = checkin_minutes - cutoff_minutes
            return "LATE", f"Late by {diff}m (Cutoff: {work_start} + {tolerance}m tolerance)"

    @classmethod
    def calculate_checkout_status(
        cls,
        db: Session,
        checkout_dt: datetime,
        admin_id: Optional[int] = None,
    ) -> Tuple[str, str]:
        """
        Calculates whether check-out is EARLY_LEAVE or PRESENT based on the admin's work_end_time.
        """
        default_end = getattr(settings, "WORK_END_TIME", "17:00")
        work_end = cls._get_admin_setting(db, admin_id, "work_end_time", default_end)

        try:
            eh, em = map(int, work_end.split(":"))
        except Exception:
            eh, em = 17, 0

        end_minutes = eh * 60 + em
        checkout_minutes = checkout_dt.hour * 60 + checkout_dt.minute

        if checkout_minutes < end_minutes:
            diff = end_minutes - checkout_minutes
            return "EARLY_LEAVE", f"Pulang Lebih Awal (-{diff}m sebelum {work_end})"
        else:
            return "PRESENT", f"Pulang Sesuai Jadwal (Check-Out: {checkout_dt.strftime('%H:%M:%S')})"

    @classmethod
    def record_face_attendance(
        cls,
        db: Session,
        image_bgr,
        admin_id: int,
        session_code: str = "REGULAR",
        attendance_type: str = "CHECK_IN",
        threshold_override: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Executes identity verification scoped strictly to the target admin's registered users
        and records the attendance event in MySQL.
        """
        # Validate attendance_type
        attendance_type = attendance_type.upper() if attendance_type else "CHECK_IN"
        if attendance_type not in ("CHECK_IN", "CHECK_OUT"):
            attendance_type = "CHECK_IN"

        # Resolve admin-specific recognition threshold if not explicitly overridden
        effective_threshold = threshold_override
        if effective_threshold is None:
            raw_thresh = cls._get_admin_setting(
                db, admin_id, "recognition_threshold", str(settings.RECOGNITION_THRESHOLD)
            )
            try:
                effective_threshold = float(raw_thresh)
            except Exception:
                effective_threshold = settings.RECOGNITION_THRESHOLD

        # 1. Fetch active registered face profiles scoped strictly to this admin
        active_profiles = (
            db.query(FaceProfile, User)
            .join(User, FaceProfile.user_id == User.id)
            .filter(User.admin_id == admin_id, User.is_active == True)
            .all()
        )

        if not active_profiles:
            return {
                "success": False,
                "status": "NO_PROFILES",
                "message": "No registered face profiles found for this admin workspace. Please register users first.",
                "record": None,
                "confidence_score": None,
            }

        candidates = [
            {
                "user_id": profile.user_id,
                "user_name": user.full_name,
                "identity_number": user.identity_number,
                "department": user.department,
                "is_active": user.is_active,
                "embedding": profile.embedding_data,
            }
            for profile, user in active_profiles
        ]

        # 2. Extract embedding from live image
        try:
            query_embedding, meta = face_service.extract_face_embedding(image_bgr, enforce_single_face=True)
        except ValueError as e:
            return {
                "success": False,
                "status": "DETECTION_ERROR",
                "message": str(e),
                "record": None,
                "confidence_score": None,
            }

        # 3. Match against candidates
        matched_candidate, best_distance = face_service.match_face(
            query_embedding=query_embedding,
            candidates=candidates,
            custom_threshold=effective_threshold,
        )

        if not matched_candidate:
            return {
                "success": False,
                "status": "UNKNOWN_FACE",
                "message": f"Face not recognized (Closest match distance: {best_distance:.3f}, threshold: {effective_threshold}).",
                "record": None,
                "confidence_score": round(best_distance, 4),
            }

        user_id = matched_candidate["user_id"]
        today_date, current_time = cls.get_current_jakarta_time()

        # 4. Check for duplicate attendance for this user, session, and type
        existing_record = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.user_id == user_id,
                AttendanceRecord.attendance_date == today_date,
                AttendanceRecord.session_code == session_code,
                AttendanceRecord.attendance_type == attendance_type,
            )
            .first()
        )

        if existing_record:
            type_label = "Check-In" if attendance_type == "CHECK_IN" else "Check-Out"
            return {
                "success": False,
                "status": "ALREADY_RECORDED",
                "message": f"Attendance already recorded today ({type_label}) for {matched_candidate['user_name']} at {existing_record.check_in_at.strftime('%H:%M:%S')}.",
                "record": cls._format_record(existing_record, matched_candidate),
                "confidence_score": round(best_distance, 4),
                "matched_user_name": matched_candidate["user_name"],
            }

        # 5. Determine attendance status using this admin's schedule rules
        if attendance_type == "CHECK_IN":
            att_status, timing_notes = cls.calculate_attendance_status(db, current_time, admin_id=admin_id)
        else:
            att_status, timing_notes = cls.calculate_checkout_status(db, current_time, admin_id=admin_id)

        # 6. Insert new attendance record into MySQL
        new_record = AttendanceRecord(
            user_id=user_id,
            attendance_date=today_date,
            check_in_at=current_time,
            check_out_at=current_time if attendance_type == "CHECK_OUT" else None,
            attendance_type=attendance_type,
            session_code=session_code,
            status=att_status,
            verification_method="FACE_RECOGNITION",
            confidence_score=round(best_distance, 4),
            notes=f"{timing_notes} | Model: {settings.FACE_MODEL_NAME}, Dist: {best_distance:.4f}",
        )

        try:
            db.add(new_record)
            db.commit()
            db.refresh(new_record)
        except IntegrityError:
            db.rollback()
            return {
                "success": False,
                "status": "ALREADY_RECORDED",
                "message": "Attendance conflict: Record already exists for this session and type.",
                "record": None,
                "confidence_score": round(best_distance, 4),
            }

        return {
            "success": True,
            "status": "SUCCESS",
            "message": f"{'Check-In' if attendance_type == 'CHECK_IN' else 'Check-Out'} recorded successfully for {matched_candidate['user_name']}.",
            "record": cls._format_record(new_record, matched_candidate),
            "confidence_score": round(best_distance, 4),
            "matched_user_name": matched_candidate["user_name"],
        }

    @classmethod
    def record_manual_attendance(
        cls,
        db: Session,
        user_id: int,
        admin_id: int,
        session_code: str = "REGULAR",
        attendance_type: str = "CHECK_IN",
        notes: Optional[str] = "Manual check-in by authorized administrator",
    ) -> Dict[str, Any]:
        """Admin override manual attendance logging scoped to the active admin. Supports CHECK_IN and CHECK_OUT."""
        attendance_type = attendance_type.upper() if attendance_type else "CHECK_IN"
        if attendance_type not in ("CHECK_IN", "CHECK_OUT"):
            attendance_type = "CHECK_IN"

        user = db.query(User).filter(User.id == user_id, User.admin_id == admin_id).first()
        if not user:
            return {"success": False, "status": "NOT_FOUND", "message": "User not found."}

        if not user.is_active:
            return {"success": False, "status": "INACTIVE_USER", "message": "Cannot check in an inactive user."}

        today_date, current_time = cls.get_current_jakarta_time()

        existing_record = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.user_id == user_id,
                AttendanceRecord.attendance_date == today_date,
                AttendanceRecord.session_code == session_code,
                AttendanceRecord.attendance_type == attendance_type,
            )
            .first()
        )

        user_info = {
            "identity_number": user.identity_number,
            "user_name": user.full_name,
            "department": user.department,
        }

        if existing_record:
            type_label = "Check-In" if attendance_type == "CHECK_IN" else "Check-Out"
            return {
                "success": False,
                "status": "ALREADY_RECORDED",
                "message": f"Attendance already recorded today ({type_label}) for {user.full_name} at {existing_record.check_in_at.strftime('%H:%M:%S')}.",
                "record": cls._format_record(existing_record, user_info),
            }

        if attendance_type == "CHECK_IN":
            att_status, timing_notes = cls.calculate_attendance_status(db, current_time, admin_id=admin_id)
        else:
            att_status, timing_notes = cls.calculate_checkout_status(db, current_time, admin_id=admin_id)

        new_record = AttendanceRecord(
            user_id=user_id,
            attendance_date=today_date,
            check_in_at=current_time,
            check_out_at=current_time if attendance_type == "CHECK_OUT" else None,
            attendance_type=attendance_type,
            session_code=session_code,
            status=att_status,
            verification_method="MANUAL_OVERRIDE",
            confidence_score=None,
            notes=f"{notes or ''} ({timing_notes})".strip(),
        )

        try:
            db.add(new_record)
            db.commit()
            db.refresh(new_record)
        except IntegrityError:
            db.rollback()
            return {
                "success": False,
                "status": "ALREADY_RECORDED",
                "message": "Duplicate attendance session conflict.",
                "record": None,
            }

        return {
            "success": True,
            "status": "SUCCESS",
            "message": f"Manual {'check-in' if attendance_type == 'CHECK_IN' else 'check-out'} recorded successfully for {user.full_name}.",
            "record": cls._format_record(new_record, user_info),
        }

    @staticmethod
    def _format_record(record: AttendanceRecord, user_info: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": record.id,
            "user_id": record.user_id,
            "identity_number": user_info.get("identity_number", ""),
            "user_name": user_info.get("user_name", ""),
            "department": user_info.get("department"),
            "attendance_date": record.attendance_date,
            "check_in_at": record.check_in_at,
            "check_out_at": record.check_out_at,
            "attendance_type": record.attendance_type,
            "session_code": record.session_code,
            "status": record.status,
            "verification_method": record.verification_method,
            "confidence_score": record.confidence_score,
            "notes": record.notes,
        }


attendance_service = AttendanceService()
