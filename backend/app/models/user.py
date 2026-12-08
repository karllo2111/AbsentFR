from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("admins.id", ondelete="CASCADE"), nullable=False, index=True)
    identity_number = Column(String(50), index=True, nullable=False)
    full_name = Column(String(100), index=True, nullable=False)
    email = Column(String(100), index=True, nullable=True)
    department = Column(String(100), index=True, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    admin = relationship("Admin", back_populates="users")
    face_profile = relationship("FaceProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("admin_id", "identity_number", name="uq_admin_identity_number"),
        UniqueConstraint("admin_id", "email", name="uq_admin_email"),
    )
