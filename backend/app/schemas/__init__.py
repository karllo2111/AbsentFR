from app.schemas.auth import LoginRequest, RegisterRequest, Token, TokenData, AdminResponse
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserListResponse
from app.schemas.face_profile import FaceRegisterRequest, FaceProfileResponse, FaceRegistrationResult
from app.schemas.attendance import (
    AttendanceRecognizeRequest,
    AttendanceRecognizeResponse,
    ManualAttendanceRequest,
    AttendanceResponse,
    AttendanceListResponse,
)
from app.schemas.setting import SettingUpdate, SystemSettingsResponse
from app.schemas.dashboard import DashboardStatsResponse, DashboardOverviewResponse, AttendanceTrendDay

__all__ = [
    "LoginRequest",
    "RegisterRequest",
    "Token",
    "TokenData",
    "AdminResponse",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserListResponse",
    "FaceRegisterRequest",
    "FaceProfileResponse",
    "FaceRegistrationResult",
    "AttendanceRecognizeRequest",
    "AttendanceRecognizeResponse",
    "ManualAttendanceRequest",
    "AttendanceResponse",
    "AttendanceListResponse",
    "SettingUpdate",
    "SystemSettingsResponse",
    "DashboardStatsResponse",
    "DashboardOverviewResponse",
    "AttendanceTrendDay",
]
