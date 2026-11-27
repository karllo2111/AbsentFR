from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class SettingUpdate(BaseModel):
    recognition_threshold: Optional[float] = Field(None, ge=0.1, le=1.0)
    default_session_code: Optional[str] = Field(None, max_length=50)
    enable_anti_spoofing: Optional[bool] = None
    anti_spoofing_blur_threshold: Optional[float] = Field(None, ge=10.0, le=300.0)
    work_start_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    work_end_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    late_tolerance_minutes: Optional[int] = Field(None, ge=0, le=180)


class SystemSettingsResponse(BaseModel):
    project_name: str
    timezone: str
    face_model_name: str
    similarity_metric: str
    recognition_threshold: float
    enable_anti_spoofing: bool
    anti_spoofing_blur_threshold: float
    default_session_code: str
    work_start_time: str
    work_end_time: str
    late_tolerance_minutes: int
    far_frr_explanation: str
