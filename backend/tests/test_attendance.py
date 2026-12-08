from datetime import date
from unittest.mock import patch
import pytest
from fastapi import status

from app.models.user import User
from app.models.face_profile import FaceProfile
from app.models.attendance import AttendanceRecord
from tests.test_face_recognition import create_dummy_base64_image


@pytest.fixture
def registered_user(db_session, default_admin):
    """Creates an active user with an enrolled face profile under the default admin."""
    user = User(
        admin_id=default_admin.id,
        identity_number="STU-001",
        full_name="John Doe",
        email="john@example.com",
        department="Computer Science",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    face_profile = FaceProfile(
        user_id=user.id,
        model_name="Facenet512",
        model_version="1.0",
        embedding_data=[1.0, 0.0, 0.0],  # 3-dim mock vector for testing
        sample_count=1,
    )
    db_session.add(face_profile)
    db_session.commit()
    return user


def test_recognize_attendance_requires_auth(client):
    dummy_img = create_dummy_base64_image()
    response = client.post(
        "/api/v1/attendance/recognize",
        json={"image": dummy_img, "session_code": "REGULAR"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_recognize_attendance_success(client, registered_user, admin_token_headers):
    # Mock extract_face_embedding to return matching vector [0.99, 0.01, 0.0]
    with patch("app.services.attendance_service.face_service.extract_face_embedding") as mock_extract:
        mock_extract.return_value = ([0.99, 0.01, 0.0], {"sharpness": 120.0})

        dummy_img = create_dummy_base64_image()
        response = client.post(
            "/api/v1/attendance/recognize",
            headers=admin_token_headers,
            json={"image": dummy_img, "session_code": "REGULAR"},
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is True
        assert data["status"] == "SUCCESS"
        assert data["matched_user_name"] == "John Doe"
        assert data["record"]["identity_number"] == "STU-001"
        assert data["record"]["verification_method"] == "FACE_RECOGNITION"


def test_recognize_attendance_duplicate_prevention(client, registered_user, admin_token_headers):
    with patch("app.services.attendance_service.face_service.extract_face_embedding") as mock_extract:
        mock_extract.return_value = ([0.99, 0.01, 0.0], {"sharpness": 120.0})
        dummy_img = create_dummy_base64_image()

        # First scan: Success
        res1 = client.post(
            "/api/v1/attendance/recognize",
            headers=admin_token_headers,
            json={"image": dummy_img, "session_code": "REGULAR"},
        )
        assert res1.status_code == status.HTTP_200_OK
        assert res1.json()["status"] == "SUCCESS"

        # Second scan on same day and session: Rejection with ALREADY_RECORDED
        res2 = client.post(
            "/api/v1/attendance/recognize",
            headers=admin_token_headers,
            json={"image": dummy_img, "session_code": "REGULAR"},
        )
        assert res2.status_code == status.HTTP_200_OK
        data2 = res2.json()
        assert data2["success"] is False
        assert data2["status"] == "ALREADY_RECORDED"
        assert "Attendance already recorded today" in data2["message"]


def test_recognize_attendance_unknown_face(client, registered_user, admin_token_headers):
    with patch("app.services.attendance_service.face_service.extract_face_embedding") as mock_extract:
        # Vector orthogonal to registered [1.0, 0.0, 0.0] -> distance = 1.0 > threshold 0.40
        mock_extract.return_value = ([0.0, 1.0, 0.0], {"sharpness": 120.0})

        dummy_img = create_dummy_base64_image()
        response = client.post(
            "/api/v1/attendance/recognize",
            headers=admin_token_headers,
            json={"image": dummy_img, "session_code": "REGULAR"},
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is False
        assert data["status"] == "UNKNOWN_FACE"
        assert "Face not recognized" in data["message"]


def test_manual_attendance_override(client, registered_user, admin_token_headers):
    response = client.post(
        "/api/v1/attendance/manual-verify",
        headers=admin_token_headers,
        json={
            "user_id": registered_user.id,
            "session_code": "REGULAR",
            "notes": "Verified visually by supervisor",
        },
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["success"] is True
    assert data["status"] == "SUCCESS"
    assert "Verified visually by supervisor" in data["record"]["notes"]
    assert data["record"]["status"] in ["ON_TIME", "TOLERATED", "LATE"]


def test_calculate_attendance_status_three_tiers(db_session, default_admin):
    from datetime import datetime
    from app.services.attendance_service import attendance_service
    from app.models.setting import SystemSetting

    # Configure 08:00 start with 15m tolerance
    db_session.query(SystemSetting).filter(
        SystemSetting.admin_id == default_admin.id,
        SystemSetting.key.in_(["work_start_time", "late_tolerance_minutes"]),
    ).delete()
    db_session.add(SystemSetting(admin_id=default_admin.id, key="work_start_time", value="08:00"))
    db_session.add(SystemSetting(admin_id=default_admin.id, key="late_tolerance_minutes", value="15"))
    db_session.commit()

    # Case 1: 07:55 -> ON_TIME
    dt_early = datetime(2026, 11, 11, 7, 55)
    status_early, notes_early = attendance_service.calculate_attendance_status(db_session, dt_early, admin_id=default_admin.id)
    assert status_early == "ON_TIME"
    assert "On Time" in notes_early

    # Case 2: 08:00 -> ON_TIME
    dt_exact = datetime(2026, 11, 11, 8, 0)
    status_exact, _ = attendance_service.calculate_attendance_status(db_session, dt_exact, admin_id=default_admin.id)
    assert status_exact == "ON_TIME"

    # Case 3: 08:10 -> TOLERATED
    dt_grace = datetime(2026, 11, 11, 8, 10)
    status_grace, notes_grace = attendance_service.calculate_attendance_status(db_session, dt_grace, admin_id=default_admin.id)
    assert status_grace == "TOLERATED"
    assert "Within Tolerance" in notes_grace
    assert "+10m grace" in notes_grace

    # Case 4: 08:15 -> TOLERATED (at cutoff)
    dt_cutoff = datetime(2026, 11, 11, 8, 15)
    status_cutoff, notes_cutoff = attendance_service.calculate_attendance_status(db_session, dt_cutoff, admin_id=default_admin.id)
    assert status_cutoff == "TOLERATED"
    assert "+15m grace" in notes_cutoff

    # Case 5: 08:16 -> LATE
    dt_late = datetime(2026, 11, 11, 8, 16)
    status_late, notes_late = attendance_service.calculate_attendance_status(db_session, dt_late, admin_id=default_admin.id)
    assert status_late == "LATE"
    assert "Late by 1m" in notes_late


def test_checkout_early_vs_ontime_status(db_session, default_admin):
    from datetime import datetime
    from app.services.attendance_service import attendance_service
    from app.models.setting import SystemSetting

    # Set work_end_time to 17:00
    db_session.query(SystemSetting).filter(
        SystemSetting.admin_id == default_admin.id,
        SystemSetting.key == "work_end_time",
    ).delete()
    db_session.add(SystemSetting(admin_id=default_admin.id, key="work_end_time", value="17:00", description="Official end time"))
    db_session.commit()

    # Case 1: 16:30 -> EARLY_LEAVE (-30m)
    dt_early = datetime(2026, 11, 11, 16, 30)
    st_early, notes_early = attendance_service.calculate_checkout_status(db_session, dt_early, admin_id=default_admin.id)
    assert st_early == "EARLY_LEAVE"
    assert "Pulang Lebih Awal" in notes_early
    assert "-30m" in notes_early

    # Case 2: 17:00 -> PRESENT (On-time departure)
    dt_exact = datetime(2026, 11, 11, 17, 0)
    st_exact, notes_exact = attendance_service.calculate_checkout_status(db_session, dt_exact, admin_id=default_admin.id)
    assert st_exact == "PRESENT"
    assert "Pulang Sesuai Jadwal" in notes_exact

    # Case 3: 17:15 -> PRESENT (Overtime/after hours departure)
    dt_late = datetime(2026, 11, 11, 17, 15)
    st_late, notes_late = attendance_service.calculate_checkout_status(db_session, dt_late, admin_id=default_admin.id)
    assert st_late == "PRESENT"
    assert "Pulang Sesuai Jadwal" in notes_late

