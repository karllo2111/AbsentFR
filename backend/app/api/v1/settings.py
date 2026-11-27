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


@router.get("", response_model=SystemSettingsResponse)
def get_settings(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Retrieves current application settings and face recognition tuning parameters."""
    threshold = _get_setting_val(db, "recognition_threshold", float(settings.RECOGNITION_THRESHOLD), float)
    session_code = _get_setting_val(db, "default_session_code", settings.DEFAULT_SESSION_CODE, str)
    enable_anti_spoofing = _get_setting_val(db, "enable_anti_spoofing", settings.ENABLE_ANTI_SPOOFING, lambda v: str(v).lower() == "true")
    blur_threshold = _get_setting_val(db, "anti_spoofing_blur_threshold", float(settings.ANTI_SPOOFING_BLUR_THRESHOLD), float)
    work_start_time = _get_setting_val(db, "work_start_time", settings.WORK_START_TIME, str)
    work_end_time = _get_setting_val(db, "work_end_time", settings.WORK_END_TIME, str)
    late_tolerance_minutes = _get_setting_val(db, "late_tolerance_minutes", int(settings.LATE_TOLERANCE_MINUTES), int)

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
    """Updates system settings and facial recognition parameters."""
    if setting_in.recognition_threshold is not None:
        _set_setting_val(db, "recognition_threshold", str(setting_in.recognition_threshold), "Face matching cosine distance threshold")
        settings.RECOGNITION_THRESHOLD = setting_in.recognition_threshold

    if setting_in.default_session_code is not None:
        _set_setting_val(db, "default_session_code", setting_in.default_session_code.strip(), "Default attendance session code")
        settings.DEFAULT_SESSION_CODE = setting_in.default_session_code.strip()

    if setting_in.enable_anti_spoofing is not None:
        _set_setting_val(db, "enable_anti_spoofing", str(setting_in.enable_anti_spoofing).lower(), "Enable passive anti-spoofing blur check")
        settings.ENABLE_ANTI_SPOOFING = setting_in.enable_anti_spoofing

    if setting_in.anti_spoofing_blur_threshold is not None:
        _set_setting_val(db, "anti_spoofing_blur_threshold", str(setting_in.anti_spoofing_blur_threshold), "Minimum Laplacian variance blur threshold")
        settings.ANTI_SPOOFING_BLUR_THRESHOLD = setting_in.anti_spoofing_blur_threshold

    if setting_in.work_start_time is not None:
        _set_setting_val(db, "work_start_time", setting_in.work_start_time.strip(), "Official work start time (HH:MM)")
        settings.WORK_START_TIME = setting_in.work_start_time.strip()

    if setting_in.work_end_time is not None:
        _set_setting_val(db, "work_end_time", setting_in.work_end_time.strip(), "Official work end time (HH:MM)")
        settings.WORK_END_TIME = setting_in.work_end_time.strip()

    if setting_in.late_tolerance_minutes is not None:
        _set_setting_val(db, "late_tolerance_minutes", str(setting_in.late_tolerance_minutes), "Late grace period tolerance in minutes")
        settings.LATE_TOLERANCE_MINUTES = setting_in.late_tolerance_minutes

    db.commit()
    return get_settings(db=db, current_admin=current_admin)


def _get_setting_val(db: Session, key: str, default_val, cast_func):
    item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if item:
        try:
            return cast_func(item.value)
        except Exception:
            return default_val
    return default_val


def _set_setting_val(db: Session, key: str, value: str, description: str):
    item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if item:
        item.value = value
        item.description = description
        item.updated_at = datetime.now(timezone.utc)
    else:
        new_item = SystemSetting(
            key=key,
            value=value,
            description=description,
        )
        db.add(new_item)
