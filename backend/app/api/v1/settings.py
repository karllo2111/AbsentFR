from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.setting import SystemSetting
from app.models.admin import Admin
from app.schemas.setting import SettingUpdate, SystemSettingsResponse
from app.api.v1.auth import get_current_admin
from app.core.config import settings

router = APIRouter(prefix="/settings", tags=["Settings"])

FAR_FRR_EXPLANATION = (
    "Threshold Trade-Off: In biometric face recognition, the distance threshold controls "
    "the decision boundary. A lower threshold (e.g., 0.30) minimizes False Acceptance Rate (FAR), "
    "preventing impostors from matching at the cost of higher False Rejection Rate (FRR) for legitimate users. "
    "A higher threshold (e.g., 0.50) relaxes requirements, reducing false rejections under difficult lighting, "
    "but increases the risk of false acceptances. The recommended baseline for Facenet512 cosine distance is 0.40."
)


def seed_default_settings(db: Session, admin_id: int) -> None:
    """Seeds default system settings for a specific admin if not already present."""
    initial_settings = [
        ("recognition_threshold", str(settings.RECOGNITION_THRESHOLD), "Face matching cosine distance threshold"),
        ("default_session_code", settings.DEFAULT_SESSION_CODE, "Default attendance session code"),
        ("enable_anti_spoofing", str(settings.ENABLE_ANTI_SPOOFING).lower(), "Enable passive anti-spoofing blur check"),
        ("anti_spoofing_blur_threshold", str(settings.ANTI_SPOOFING_BLUR_THRESHOLD), "Minimum Laplacian blur threshold"),
        ("work_start_time", settings.WORK_START_TIME, "Official work start time (HH:MM)"),
        ("work_end_time", settings.WORK_END_TIME, "Official work end time (HH:MM)"),
        ("late_tolerance_minutes", str(settings.LATE_TOLERANCE_MINUTES), "Late grace period tolerance in minutes"),
    ]
    for key, val, desc in initial_settings:
        item = (
            db.query(SystemSetting)
            .filter(SystemSetting.admin_id == admin_id, SystemSetting.key == key)
            .first()
        )
        if not item:
            db.add(SystemSetting(admin_id=admin_id, key=key, value=val, description=desc))
    db.commit()


@router.get("", response_model=SystemSettingsResponse)
def get_settings(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Retrieves current application settings and face recognition tuning parameters for the active admin."""
    threshold = _get_setting_val(db, current_admin.id, "recognition_threshold", float(settings.RECOGNITION_THRESHOLD), float)
    session_code = _get_setting_val(db, current_admin.id, "default_session_code", settings.DEFAULT_SESSION_CODE, str)
    enable_anti_spoofing = _get_setting_val(db, current_admin.id, "enable_anti_spoofing", settings.ENABLE_ANTI_SPOOFING, lambda v: str(v).lower() == "true")
    blur_threshold = _get_setting_val(db, current_admin.id, "anti_spoofing_blur_threshold", float(settings.ANTI_SPOOFING_BLUR_THRESHOLD), float)
    work_start_time = _get_setting_val(db, current_admin.id, "work_start_time", settings.WORK_START_TIME, str)
    work_end_time = _get_setting_val(db, current_admin.id, "work_end_time", settings.WORK_END_TIME, str)
    late_tolerance_minutes = _get_setting_val(db, current_admin.id, "late_tolerance_minutes", int(settings.LATE_TOLERANCE_MINUTES), int)

    return SystemSettingsResponse(
        project_name=settings.PROJECT_NAME,
        timezone=settings.TIMEZONE,
        face_model_name=settings.FACE_MODEL_NAME,
        similarity_metric=settings.SIMILARITY_METRIC,
        recognition_threshold=threshold,
        enable_anti_spoofing=enable_anti_spoofing,
        anti_spoofing_blur_threshold=blur_threshold,
        default_session_code=session_code,
        work_start_time=work_start_time,
        work_end_time=work_end_time,
        late_tolerance_minutes=late_tolerance_minutes,
        far_frr_explanation=FAR_FRR_EXPLANATION,
    )


@router.put("", response_model=SystemSettingsResponse)
def update_settings(
    setting_in: SettingUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Updates system settings and facial recognition parameters for the active admin."""
    if setting_in.recognition_threshold is not None:
        _set_setting_val(db, current_admin.id, "recognition_threshold", str(setting_in.recognition_threshold), "Face matching cosine distance threshold")

    if setting_in.default_session_code is not None:
        _set_setting_val(db, current_admin.id, "default_session_code", setting_in.default_session_code.strip(), "Default attendance session code")

    if setting_in.enable_anti_spoofing is not None:
        _set_setting_val(db, current_admin.id, "enable_anti_spoofing", str(setting_in.enable_anti_spoofing).lower(), "Enable passive anti-spoofing blur check")

    if setting_in.anti_spoofing_blur_threshold is not None:
        _set_setting_val(db, current_admin.id, "anti_spoofing_blur_threshold", str(setting_in.anti_spoofing_blur_threshold), "Minimum Laplacian variance blur threshold")

    if setting_in.work_start_time is not None:
        _set_setting_val(db, current_admin.id, "work_start_time", setting_in.work_start_time.strip(), "Official work start time (HH:MM)")

    if setting_in.work_end_time is not None:
        _set_setting_val(db, current_admin.id, "work_end_time", setting_in.work_end_time.strip(), "Official work end time (HH:MM)")

    if setting_in.late_tolerance_minutes is not None:
        _set_setting_val(db, current_admin.id, "late_tolerance_minutes", str(setting_in.late_tolerance_minutes), "Late grace period tolerance in minutes")

    db.commit()
    return get_settings(db=db, current_admin=current_admin)


def _get_setting_val(db: Session, admin_id: int, key: str, default_val, cast_func):
    item = (
        db.query(SystemSetting)
        .filter(SystemSetting.admin_id == admin_id, SystemSetting.key == key)
        .first()
    )
    if item:
        try:
            return cast_func(item.value)
        except Exception:
            return default_val
    return default_val


def _set_setting_val(db: Session, admin_id: int, key: str, value: str, description: str):
    item = (
        db.query(SystemSetting)
        .filter(SystemSetting.admin_id == admin_id, SystemSetting.key == key)
        .first()
    )
    if item:
        item.value = value
        item.description = description
        item.updated_at = datetime.now(timezone.utc)
    else:
        new_item = SystemSetting(
            admin_id=admin_id,
            key=key,
            value=value,
            description=description,
        )
        db.add(new_item)
