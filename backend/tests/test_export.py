from datetime import date
from fastapi import status
from app.models.user import User
from app.models.attendance import AttendanceRecord


def test_export_attendance_csv(client, db_session, admin_token_headers, default_admin):
    # Seed user & record
    user = User(
        admin_id=default_admin.id,
        identity_number="STU-EXP",
        full_name="Export Tester",
        department="Science",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    rec = AttendanceRecord(
        user_id=user.id,
        attendance_date=date.today(),
        check_in_at=date.today(),
        session_code="REGULAR",
        status="PRESENT",
        verification_method="FACE_RECOGNITION",
        confidence_score=0.15,
        notes="Automated test check-in",
    )
    db_session.add(rec)
    db_session.commit()

    response = client.get("/api/v1/attendance/export", headers=admin_token_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert "attachment; filename=" in response.headers["content-disposition"]

    content = response.text
    # Verify CSV headers
    assert "Record ID,Identity Number,Full Name,Department" in content
    assert "STU-EXP" in content
    assert "Export Tester" in content
