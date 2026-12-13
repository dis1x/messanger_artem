"""API-тесты регистрации, входа и сессий ART."""

from __future__ import annotations

import uuid

from art_helpers import Api


def unique_email() -> str:
    return f"auth{uuid.uuid4().hex[:12]}@mer.ci.nsu.ru"


def test_health_reports_ready(api):
    response = api.get("/api/health", auth=False)
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "ART"
    assert payload["database"] == "ready"
    assert payload["websocket"] == "ready"


def test_register_creates_student_account(api):
    email = unique_email()
    response = api.post(
        "/api/auth/register",
        auth=False,
        json={"email": email, "password": "Password123!", "name": "Новый студент"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["user"]["email"] == email
    assert payload["user"]["role"] == "student"
    assert payload["token"]

    me = api.get("/api/me", headers={"Authorization": f"Bearer {payload['token']}"}, auth=False)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == email


def test_register_rejects_foreign_email_domain(api):
    response = api.post(
        "/api/auth/register",
        auth=False,
        json={"email": "student@example.com", "password": "Password123!"},
    )
    assert response.status_code == 400
    assert "mer.ci.nsu.ru" in response.json()["error"]


def test_register_rejects_short_password(api):
    response = api.post(
        "/api/auth/register",
        auth=False,
        json={"email": unique_email(), "password": "short"},
    )
    assert response.status_code == 400
    assert "8" in response.json()["error"]


def test_register_rejects_duplicate_email(new_account, api):
    account = new_account()
    response = api.post(
        "/api/auth/register",
        auth=False,
        json={"email": account.email, "password": "Password123!"},
    )
    assert response.status_code == 409


def test_register_does_not_allow_self_assigned_admin(api):
    response = api.post(
        "/api/auth/register",
        auth=False,
        json={"email": unique_email(), "password": "Password123!", "role": "admin"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "Недопустимая роль"


def test_main_admin_email_gets_admin_role(main_admin):
    assert main_admin.email == "tarachyovaa@mer.ci.nsu.ru"
    assert main_admin.user["role"] == "admin"
    me = main_admin.api.get("/api/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "admin"


def test_login_rejects_wrong_password(new_account, api):
    account = new_account()
    response = api.post(
        "/api/auth/login",
        auth=False,
        json={"email": account.email, "password": "WrongPass123!"},
    )
    assert response.status_code == 401


def test_login_returns_token_and_logout_invalidates_session(new_account, api):
    account = new_account()
    login = api.post(
        "/api/auth/login",
        auth=False,
        json={"email": account.email, "password": account.password},
    )
    assert login.status_code == 200
    token = login.json()["token"]

    me = api.get("/api/me", headers={"Authorization": f"Bearer {token}"}, auth=False)
    assert me.status_code == 200

    logout = api.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"}, auth=False)
    assert logout.status_code == 204

    after = api.get("/api/me", headers={"Authorization": f"Bearer {token}"}, auth=False)
    assert after.status_code == 401


def test_admin_password_reset_flow(new_account, main_admin):
    account = new_account()

    reset = main_admin.api.post(f"/api/admin/users/{account.id}/reset-password")
    assert reset.status_code == 204

    denied = account.api.get("/api/chats")
    assert denied.status_code == 401

    login = Api(main_admin.base_url).post(
        "/api/auth/login",
        auth=False,
        json={"email": account.email, "password": account.password},
    )
    assert login.status_code == 409
    data = login.json()
    assert data["requiresPasswordReset"] is True
    reset_token = data["resetToken"]

    weak = account.api.post(
        "/api/auth/reset-password",
        auth=False,
        json={"resetToken": reset_token, "password": "123", "confirmPassword": "123"},
    )
    assert weak.status_code == 400

    changed = account.api.post(
        "/api/auth/reset-password",
        auth=False,
        json={"resetToken": reset_token, "password": "NewPassword123!", "confirmPassword": "NewPassword123!"},
    )
    assert changed.status_code == 200
    assert changed.json()["user"]["email"] == account.email

    old = account.api.post(
        "/api/auth/login",
        auth=False,
        json={"email": account.email, "password": account.password},
    )
    assert old.status_code == 401

    fresh = account.api.post(
        "/api/auth/login",
        auth=False,
        json={"email": account.email, "password": "NewPassword123!"},
    )
    assert fresh.status_code == 200
