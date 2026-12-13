"""API-тесты чатов, групп и каналов."""

from __future__ import annotations

from art_helpers import chat_from_list, create_chat


def test_create_chat_validates_type_and_members(new_account):
    owner = new_account()

    bad_type = owner.api.post(
        "/api/chats",
        json={"type": "forum", "name": "Форум", "memberIds": [owner.id]},
    )
    assert bad_type.status_code == 400

    no_members = owner.api.post(
        "/api/chats",
        json={"type": "group", "name": "Пустая группа", "memberIds": []},
    )
    assert no_members.status_code == 400


def test_create_group_assigns_owner_chat_admin_and_member(new_account):
    owner = new_account()
    trusted = new_account()
    regular = new_account()

    chat = create_chat(
        owner,
        "group",
        "Учебная группа",
        members=(trusted, regular),
        admin_ids=(trusted.id,),
        description="Подготовка к сессии",
    )

    assert chat_from_list(owner, chat["id"])["member_role"] == "owner"
    assert chat_from_list(trusted, chat["id"])["member_role"] == "admin"
    assert chat_from_list(regular, chat["id"])["member_role"] == "member"
    assert chat_from_list(regular, chat["id"])["description"] == "Подготовка к сессии"


def test_student_cannot_create_channel(new_account):
    student = new_account(role="student")
    member = new_account()
    response = student.api.post(
        "/api/chats",
        json={"type": "channel", "name": "Новости", "memberIds": [member.id]},
    )
    assert response.status_code == 403


def test_teacher_can_create_channel(new_account):
    teacher = new_account(role="teacher")
    member = new_account()
    chat = create_chat(teacher, "channel", "Новости кафедры", members=(member,))
    assert chat["type"] == "channel"
    assert chat_from_list(teacher, chat["id"])["member_role"] == "owner"


def test_owner_can_update_chat_description(new_account):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Старое название", members=(member,))

    response = owner.api.patch(
        f"/api/chats/{chat['id']}",
        json={"name": "Новое название", "description": "Новое описание"},
    )
    assert response.status_code == 200
    updated = response.json()["chat"]
    assert updated["name"] == "Новое название"
    assert updated["description"] == "Новое описание"
    assert chat_from_list(member, chat["id"])["description"] == "Новое описание"


def test_regular_member_cannot_update_chat(new_account):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Закрытая группа", members=(member,))

    response = member.api.patch(
        f"/api/chats/{chat['id']}",
        json={"name": "Захват группы", "description": "Лишнее"},
    )
    assert response.status_code == 403


def test_delete_chat_allowed_only_to_owner_or_system_admin(new_account, main_admin):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Временная группа", members=(member,))

    assert member.api.delete(f"/api/chats/{chat['id']}").status_code == 403
    assert owner.api.delete(f"/api/chats/{chat['id']}").status_code == 204

    another = create_chat(owner, "group", "Группа для админа", members=(member,))
    assert main_admin.api.delete(f"/api/chats/{another['id']}").status_code == 204


def test_chat_list_reports_unread_and_last_message(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Группа с сообщением", members=(member,))

    owner_ws = ws_factory(owner)
    owner_ws.send(chat["id"], "Привет, группа")
    owner_ws.receive("message")

    listed = chat_from_list(member, chat["id"])
    assert listed["unread_count"] == 1
    assert listed["last_message"] == "Привет, группа"
