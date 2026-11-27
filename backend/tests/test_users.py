import pytest
from fastapi import status


def test_create_user(client, admin_token_headers):
    response = client.post(
        "/api/v1/users",
        headers=admin_token_headers,
        json={
            "identity_number": "EMP-2026-001",
            "full_name": "Alice Johnson",
            "email": "alice@example.com",
            "department": "Engineering",
            "is_active": True,
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["identity_number"] == "EMP-2026-001"
    assert data["full_name"] == "Alice Johnson"
    assert data["is_active"] is True
    assert data["has_face_profile"] is False


def test_create_user_duplicate_id(client, admin_token_headers):
    user_payload = {
        "identity_number": "EMP-DUPLICATE",
        "full_name": "First User",
        "email": "first@example.com",
    }
    client.post("/api/v1/users", headers=admin_token_headers, json=user_payload)

    # Attempt to create duplicate
    dup_payload = {
        "identity_number": "EMP-DUPLICATE",
        "full_name": "Second User",
        "email": "second@example.com",
    }
    response = client.post("/api/v1/users", headers=admin_token_headers, json=dup_payload)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "already exists" in response.json()["detail"]


def test_list_users_with_filter_and_search(client, admin_token_headers):
    # Create two users
    client.post(
        "/api/v1/users",
        headers=admin_token_headers,
        json={"identity_number": "EMP-A", "full_name": "Bob Smith", "department": "IT"},
    )
    client.post(
        "/api/v1/users",
        headers=admin_token_headers,
        json={"identity_number": "EMP-B", "full_name": "Charlie Brown", "department": "Finance"},
    )

    # Search by name
    res_search = client.get("/api/v1/users?search=Charlie", headers=admin_token_headers)
    assert res_search.status_code == status.HTTP_200_OK
    data = res_search.json()
    assert data["total"] == 1
    assert data["items"][0]["full_name"] == "Charlie Brown"

    # Filter by department
    res_dept = client.get("/api/v1/users?department=IT", headers=admin_token_headers)
    assert res_dept.status_code == status.HTTP_200_OK
    assert res_dept.json()["total"] == 1
    assert res_dept.json()["items"][0]["full_name"] == "Bob Smith"


def test_update_and_delete_user(client, admin_token_headers):
    create_res = client.post(
        "/api/v1/users",
        headers=admin_token_headers,
        json={"identity_number": "EMP-DEL", "full_name": "David Miller"},
    )
    user_id = create_res.json()["id"]

    # Update
    update_res = client.put(
        f"/api/v1/users/{user_id}",
        headers=admin_token_headers,
        json={"full_name": "David M. Miller", "is_active": False},
    )
    assert update_res.status_code == status.HTTP_200_OK
    assert update_res.json()["full_name"] == "David M. Miller"
    assert update_res.json()["is_active"] is False

    # Delete
    del_res = client.delete(f"/api/v1/users/{user_id}", headers=admin_token_headers)
    assert del_res.status_code == status.HTTP_200_OK

    # Verify not found
    get_res = client.get(f"/api/v1/users/{user_id}", headers=admin_token_headers)
    assert get_res.status_code == status.HTTP_404_NOT_FOUND
