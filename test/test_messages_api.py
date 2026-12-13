"""API- и WebSocket-тесты сообщений, закреплений и вложений."""

from __future__ import annotations

from art_helpers import chat_from_list, create_chat


def send(client, chat_id: int, text: str = "", attachment: dict | None = None) -> dict:
    client.send(chat_id, text, attachment)
    return client.receive("message")


def test_websocket_message_is_delivered_to_chat_member(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Живая группа", members=(member,))

    owner_ws = ws_factory(owner)
    member_ws = ws_factory(member)
    event = send(owner_ws, chat["id"], "Сообщение по WebSocket")

    received = member_ws.receive("message")
    assert received["messageId"] == event["messageId"]
    assert received["text"] == "Сообщение по WebSocket"
    assert received["authorId"] == owner.id
    assert received["chatId"] == chat["id"]


def test_non_member_cannot_read_messages(new_account):
    owner = new_account()
    member = new_account()
    outsider = new_account()
    chat = create_chat(owner, "group", "Секретная группа", members=(member,))

    response = outsider.api.get(f"/api/chats/{chat['id']}/messages")
    assert response.status_code == 403


def test_unread_count_resets_after_read(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Группа с непрочитанным", members=(member,))

    send(ws_factory(owner), chat["id"], "Непрочитанное сообщение")

    before = chat_from_list(member, chat["id"])
    assert before["unread_count"] == 1

    assert member.api.post(f"/api/chats/{chat['id']}/read").status_code == 204

    after = chat_from_list(member, chat["id"])
    assert after["unread_count"] == 0


def test_pin_permissions_in_group(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Группа с закреплением", members=(member,))

    event = send(ws_factory(owner), chat["id"], "Важное объявление")

    owner_pin = owner.api.post(f"/api/messages/{event['messageId']}/pin")
    assert owner_pin.status_code == 200
    assert owner_pin.json()["pinned"] is True

    member_pin = member.api.post(f"/api/messages/{event['messageId']}/pin")
    assert member_pin.status_code == 403

    history = member.api.get(f"/api/chats/{chat['id']}/messages")
    assert history.status_code == 200
    pinned = history.json()["pinnedMessages"]
    assert any(item["id"] == event["messageId"] for item in pinned)


def test_member_can_pin_message_in_private_chat(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "private", members=(member,))

    event = send(ws_factory(member), chat["id"], "Личное сообщение")

    response = member.api.post(f"/api/messages/{event['messageId']}/pin")
    assert response.status_code == 200
    assert response.json()["pinned"] is True


def test_delete_rules_for_messages(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat_admin = new_account()
    chat = create_chat(
        owner,
        "group",
        "Группа с модерацией",
        members=(member, chat_admin),
        admin_ids=(chat_admin.id,),
    )
    owner_ws = ws_factory(owner)

    own = send(owner_ws, chat["id"], "Своё сообщение")
    assert owner.api.delete(f"/api/messages/{own['messageId']}").status_code == 204
    assert chat_from_list(owner, chat["id"])["last_message"] == "Сообщение удалено"

    foreign = send(owner_ws, chat["id"], "Чужое сообщение")
    assert member.api.delete(f"/api/messages/{foreign['messageId']}").status_code == 403
    assert chat_admin.api.delete(f"/api/messages/{foreign['messageId']}").status_code == 204

    history = member.api.get(f"/api/chats/{chat['id']}/messages")
    ids = {item["id"] for item in history.json()["messages"]}
    assert own["messageId"] not in ids
    assert foreign["messageId"] not in ids


def test_edit_message_only_by_author(new_account, ws_factory):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Группа с редактированием", members=(member,))

    event = send(ws_factory(owner), chat["id"], "Черновик")

    edited = owner.api.patch(
        f"/api/messages/{event['messageId']}",
        json={"text": "Исправленный текст"},
    )
    assert edited.status_code == 200
    assert edited.json()["message"]["text"] == "Исправленный текст"
    assert edited.json()["message"]["edited"] == 1

    denied = member.api.patch(
        f"/api/messages/{event['messageId']}",
        json={"text": "Чужая правка"},
    )
    assert denied.status_code == 403

    empty = owner.api.patch(
        f"/api/messages/{event['messageId']}",
        json={"text": "   "},
    )
    assert empty.status_code == 400


def test_channel_member_cannot_send_message(new_account, ws_factory):
    teacher = new_account(role="teacher")
    student = new_account(role="student")
    chat = create_chat(teacher, "channel", "Канал преподавателя", members=(student,))

    student_ws = ws_factory(student)
    student_ws.send(chat["id"], "Студент пишет в канал")
    error = student_ws.receive("error")
    assert "владелец и администраторы" in error["error"]

    history = teacher.api.get(f"/api/chats/{chat['id']}/messages")
    assert history.status_code == 200
    assert history.json()["messages"] == []


def test_channel_owner_can_send_message(new_account, ws_factory):
    teacher = new_account(role="teacher")
    student = new_account(role="student")
    chat = create_chat(teacher, "channel", "Новости для студентов", members=(student,))

    student_ws = ws_factory(student)
    event = send(ws_factory(teacher), chat["id"], "Расписание на завтра")

    received = student_ws.receive("message")
    assert received["messageId"] == event["messageId"]
    assert received["text"] == "Расписание на завтра"


def test_upload_and_send_attachment(new_account, ws_factory, backend):
    owner = new_account()
    member = new_account()
    chat = create_chat(owner, "group", "Группа с файлами", members=(member,))

    uploaded = owner.api.post(
        "/api/uploads",
        files={"file": ("note.txt", b"hello art", "text/plain")},
    )
    assert uploaded.status_code == 201
    attachment = uploaded.json()["attachment"]
    assert attachment["path"].startswith("/uploads/")
    assert attachment["path"].endswith(".txt")
    assert attachment["name"] == "note.txt"
    assert attachment["size"] == len(b"hello art")

    member_ws = ws_factory(member)
    send(ws_factory(owner), chat["id"], "", attachment)
    received = member_ws.receive("message")
    assert received["attachment"]["path"] == attachment["path"]

    history = member.api.get(f"/api/chats/{chat['id']}/messages")
    files = history.json()["messages"][0]["attachments"]
    assert files[0]["path"] == attachment["path"]
    assert files[0]["name"] == "note.txt"

    download = owner.api.get(attachment["path"])
    assert download.status_code == 200
    assert download.content == b"hello art"
