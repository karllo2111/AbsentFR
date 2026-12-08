import pytest
from fastapi import status


def test_login_success(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrongpassword"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Incorrect username or password" in response.json()["detail"]


def test_login_invalid_username(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "nonexistent_admin", "password": "password"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_get_current_admin(client, admin_token_headers):
    response = client.get("/api/v1/auth/me", headers=admin_token_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["username"] == "admin"


def test_get_current_admin_unauthorized(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_register_admin_and_duplicate_rejection(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "username": "admin_baru",
            "password": "secret123",
            "organization_name": "SMK Test 1",
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()
    assert "access_token" in data
    assert data["admin"]["username"] == "admin_baru"
    assert data["admin"]["organization_name"] == "SMK Test 1"

    # Duplicate username (case-insensitive) is rejected
    dup_res = client.post(
        "/api/v1/auth/register",
        json={"username": "ADMIN_BARU", "password": "secret123"},
    )
    assert dup_res.status_code == status.HTTP_400_BAD_REQUEST
    assert "already registered" in dup_res.json()["detail"]
