from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


class AttendanceRecognizeRequest(BaseModel):
    image: str = Field(..., description="Base64 encoded webcam image (data:image/jpeg;base64,... or raw base64)")
    session_code: Optional[str] = "REGULAR"
    attendance_type: Optional[str] = "CHECK_IN"  # CHECK_IN or CHECK_OUT


class ManualAttendanceRequest(BaseModel):
    user_id: int
    session_code: Optional[str] = "REGULAR"
    notes: Optional[str] = "Manual check-in by authorized administrator"
    attendance_type: Optional[str] = "CHECK_IN"  # CHECK_IN or CHECK_OUT


class AttendanceResponse(BaseModel):
    id: int
    user_id: int
    identity_number: str
    user_name: str
    department: Optional[str] = None
    attendance_date: date
    check_in_at: datetime
    check_out_at: Optional[datetime] = None
    attendance_type: str = "CHECK_IN"
    session_code: str
    status: str
    verification_method: str
    confidence_score: Optional[float] = None
    notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AttendanceRecognizeResponse(BaseModel):
    success: bool
    status: str  # SUCCESS, ALREADY_RECORDED, UNKNOWN_FACE, INACTIVE_USER, ERROR, SPOOF_DETECTED
    message: str
    record: Optional[AttendanceResponse] = None
    confidence_score: Optional[float] = None
    matched_user_name: Optional[str] = None


class AttendanceListResponse(BaseModel):
    total: int
    page: int
    limit: int
    items: List[AttendanceResponse]

