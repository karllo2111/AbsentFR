from unittest.mock import patch
from fastapi import status

from app.models.admin import Admin
from app.models.face_profile import FaceProfile
from tests.test_face_recognition import create_dummy_base64_image


def _register_admin(client, username: str, org: str = None):
    res = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": "password123", "organization_name": org},
    )
    assert res.status_code == status.HTTP_201_CREATED
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["admin"]


def test_per_admin_data_isolation_end_to_end(client, db_session):
    """
    Verifies full multi-tenant isolation:
    - Orang A registers under Admin 1 -> visible, scannable, and tracked in Admin 1 only.
    - Admin 2 does NOT see Orang A in users, dashboard, history, or scanner.
    - Orang A can also register independently under Admin 2 (even with same identity_number/email)
      and attend separately on Admin 2's scanner.
    """
    headers_1, admin_1 = _register_admin(client, "admin1", "Org Satu")
    headers_2, admin_2 = _register_admin(client, "admin2", "Org Dua")

    # 1. Admin 1 creates Orang A
    create_1 = client.post(
        "/api/v1/users",
        headers=headers_1,
        json={
            "identity_number": "ID-ORANG-A",
            "full_name": "Orang A",
            "email": "oranga@example.com",
            "department": "IT",
        },
    )
    assert create_1.status_code == status.HTTP_201_CREATED
    user_a_in_1 = create_1.json()

    # Enroll face profile for Orang A in Admin 1
    db_session.add(
        FaceProfile(
            user_id=user_a_in_1["id"],
            model_name="Facenet512",
            model_version="1.0",
            embedding_data=[1.0, 0.0, 0.0],
            sample_count=1,
        )
    )
    db_session.commit()

    # 2. Admin 2 cannot see Orang A in users, dashboard, or history
    list_2 = client.get("/api/v1/users", headers=headers_2)
    assert list_2.status_code == status.HTTP_200_OK
    assert list_2.json()["total"] == 0

    dash_2 = client.get("/api/v1/dashboard/overview", headers=headers_2)
    assert dash_2.status_code == status.HTTP_200_OK
    assert dash_2.json()["stats"]["total_users"] == 0
    assert dash_2.json()["stats"]["registered_faces"] == 0

    # Admin 2 cannot modify/read/delete Admin 1's user
    assert client.get(f"/api/v1/users/{user_a_in_1['id']}", headers=headers_2).status_code == status.HTTP_404_NOT_FOUND
    assert client.delete(f"/api/v1/users/{user_a_in_1['id']}", headers=headers_2).status_code == status.HTTP_404_NOT_FOUND

    # 3. Scanning Orang A's face on Admin 2's page fails (NO_PROFILES)
    dummy_img = create_dummy_base64_image()
    with patch("app.services.attendance_service.face_service.extract_face_embedding") as mock_extract:
        mock_extract.return_value = ([0.99, 0.01, 0.0], {"sharpness": 120.0})

        scan_on_2 = client.post(
            "/api/v1/attendance/recognize",
            headers=headers_2,
            json={"image": dummy_img},
        )
        assert scan_on_2.status_code == status.HTTP_200_OK
        assert scan_on_2.json()["success"] is False
        assert scan_on_2.json()["status"] == "NO_PROFILES"

        # Scanning Orang A's face on Admin 1's page succeeds!
        scan_on_1 = client.post(
            "/api/v1/attendance/recognize",
            headers=headers_1,
            json={"image": dummy_img},
        )
        assert scan_on_1.status_code == status.HTTP_200_OK
        assert scan_on_1.json()["success"] is True
        assert scan_on_1.json()["matched_user_name"] == "Orang A"

    # Admin 1 history has 1 record; Admin 2 history still has 0
    assert client.get("/api/v1/attendance", headers=headers_1).json()["total"] == 1
    assert client.get("/api/v1/attendance", headers=headers_2).json()["total"] == 0

    # 4. Now Orang A ALSO registers in Admin 2 with the exact same ID & email -> ALLOWED!
    create_2 = client.post(
        "/api/v1/users",
        headers=headers_2,
        json={
            "identity_number": "ID-ORANG-A",
            "full_name": "Orang A",
            "email": "oranga@example.com",
            "department": "IT",
        },
    )
    assert create_2.status_code == status.HTTP_201_CREATED
    user_a_in_2 = create_2.json()
    assert user_a_in_2["id"] != user_a_in_1["id"]

    db_session.add(
        FaceProfile(
            user_id=user_a_in_2["id"],
            model_name="Facenet512",
            model_version="1.0",
            embedding_data=[1.0, 0.0, 0.0],
            sample_count=1,
        )
    )
    db_session.commit()

    # Now Orang A can also attend on Admin 2's page/kiosk!
    with patch("app.services.attendance_service.face_service.extract_face_embedding") as mock_extract:
        mock_extract.return_value = ([0.99, 0.01, 0.0], {"sharpness": 120.0})
        scan_on_2_after = client.post(
            "/api/v1/attendance/recognize",
            headers=headers_2,
            json={"image": dummy_img},
        )
        assert scan_on_2_after.status_code == status.HTTP_200_OK
        assert scan_on_2_after.json()["success"] is True
        assert scan_on_2_after.json()["matched_user_name"] == "Orang A"

    assert client.get("/api/v1/attendance", headers=headers_2).json()["total"] == 1

    # 5. Settings are also isolated per admin
    client.put("/api/v1/settings", headers=headers_1, json={"work_start_time": "07:30"})
    client.put("/api/v1/settings", headers=headers_2, json={"work_start_time": "09:00"})
    assert client.get("/api/v1/settings", headers=headers_1).json()["work_start_time"] == "07:30"
    assert client.get("/api/v1/settings", headers=headers_2).json()["work_start_time"] == "09:00"
