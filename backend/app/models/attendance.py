from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, Date, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_date = Column(Date, nullable=False, index=True)
    check_in_at = Column(DateTime, nullable=False, index=True)
    check_out_at = Column(DateTime, nullable=True)
    attendance_type = Column(String(10), nullable=False, default="CHECK_IN", index=True)
    session_code = Column(String(50), nullable=False, default="REGULAR", index=True)
    status = Column(String(20), nullable=False, default="PRESENT", index=True)
    verification_method = Column(String(50), nullable=False, default="FACE_RECOGNITION")
    confidence_score = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user = relationship("User", back_populates="attendance_records")

    __table_args__ = (
        UniqueConstraint(
            "user_id", "attendance_date", "session_code", "attendance_type",
            name="uq_user_date_session_type"
        ),
    )

