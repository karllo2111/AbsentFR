from datetime import date
from typing import List, Optional
from pydantic import BaseModel
from app.schemas.attendance import AttendanceResponse


class DashboardStatsResponse(BaseModel):
    total_users: int
    active_users: int
    registered_faces: int
    present_today: int
    on_time_today: int = 0
    tolerated_today: int = 0
    late_today: int = 0
    absent_today: int
    attendance_rate: float
    current_date: str
    timezone: str


class AttendanceTrendDay(BaseModel):
    date: str
    present_count: int
    total_users: int


class DashboardOverviewResponse(BaseModel):
    stats: DashboardStatsResponse
    trend: List[AttendanceTrendDay]
    recent_attendance: List[AttendanceResponse]
