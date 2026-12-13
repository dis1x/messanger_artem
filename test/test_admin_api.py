"""API-тесты административной панели и разграничения прав."""

from __future__ import annotations


def test_regular_user_cannot_change_roles(new_account):
    user = new_account()
    victim = new_account()
    response = user.api.patch(
        f"/api/admin/users/{victim.id}",
        json={"role": "admin", "name": victim.name},
    )
    assert response.status_code == 403


def test_main_admin_can_promote_user_to_admin(new_account, promote):
    user = new_account()
    updated = promote(user, "admin")
    assert updated["role"] == "admin"
    me = user.api.get("/api/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "admin"


def test_assigned_admin_cannot_promote_others_to_admin(new_account, promote):
    admin = new_account()
    promote(admin, "admin")
    victim = new_account()

    response = admin.api.patch(
        f"/api/admin/users/{victim.id}",
        json={"role": "admin", "name": victim.name},
    )
    assert response.status_code == 403
    assert "главный администратор" in response.json()["error"]


def test_admin_can_rename_user_and_list_entities(new_account, promote):
    admin = new_account()
    promote(admin, "admin")
    user = new_account()

    renamed = admin.api.patch(
        f"/api/admin/users/{user.id}",
        json={"role": "student", "name": "Переименованный"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["user"]["name"] == "Переименованный"

    users = admin.api.get("/api/users")
    assert users.status_code == 200
    assert any(item["id"] == user.id for item in users.json()["users"])

    chats = admin.api.get("/api/admin/chats")
    assert chats.status_code == 200
    assert isinstance(chats.json()["chats"], list)


def test_admin_password_change_invalidates_old_sessions(new_account, promote):
    admin = new_account()
    promote(admin, "admin")
    user = new_account()
    token_before = user.api.get("/api/me")
    assert token_before.status_code == 200

    changed = admin.api.patch(
        f"/api/admin/users/{user.id}/password",
        json={"password": "ChangedPass123!"},
    )
    assert changed.status_code == 204

    assert user.api.get("/api/me").status_code == 401

    fresh = user.api.post(
        "/api/auth/login",
        auth=False,
        json={"email": user.email, "password": "ChangedPass123!"},
    )
    assert fresh.status_code == 200


def test_admin_reset_password_marks_account_and_drops_sessions(new_account, promote):
    admin = new_account()
    promote(admin, "admin")
    user = new_account()

    reset = admin.api.post(f"/api/admin/users/{user.id}/reset-password")
    assert reset.status_code == 204
    assert user.api.get("/api/me").status_code == 401

    login = user.api.post(
        "/api/auth/login",
        auth=False,
        json={"email": user.email, "password": user.password},
    )
    assert login.status_code == 409
    assert login.json()["requiresPasswordReset"] is True


def test_admin_logs_are_available_only_to_admins(new_account, promote):
    admin = new_account()
    promote(admin, "admin")
    user = new_account()

    assert user.api.get("/api/admin/logs").status_code == 403
    allowed = admin.api.get("/api/admin/logs")
    assert allowed.status_code == 200
    assert isinstance(allowed.json()["logs"], list)


def test_admin_backup_returns_sqlite_database(new_account, promote):
    admin = new_account()
    promote(admin, "admin")

    response = admin.api.get("/api/admin/backup")
    assert response.status_code == 200
    assert response.content.startswith(b"SQLite format 3")
    assert "attachment" in response.headers.get("Content-Disposition", "").lower()

    assert new_account().api.get("/api/admin/backup").status_code == 403
