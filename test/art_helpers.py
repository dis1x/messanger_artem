"""Вспомогательные классы для API-, WebSocket- и Selenium-тестов ART.

Модуль не содержит самих тестов: только небольшой клиент REST API,
WebSocket-клиент и фабрику аккаунтов. Благодаря этому тесты читаются как
сценарии, а не как набор повторяющихся запросов.
"""

from __future__ import annotations

import json
import time
from urllib.parse import quote

import requests
import websocket
from websocket import WebSocketTimeoutException

DEFAULT_TIMEOUT = 15


class Api:
    """Минимальный клиент REST API ART с необязательным Bearer-токеном."""

    def __init__(self, base_url: str, token: str | None = None, timeout: int = DEFAULT_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, method: str, path: str, auth: bool = True, **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        if auth:
            if not self.token:
                raise AssertionError("Для защищённого запроса нужен токен")
            headers["Authorization"] = f"Bearer {self.token}"
        return requests.request(
            method,
            f"{self.base_url}{path}",
            headers=headers,
            timeout=self.timeout,
            **kwargs,
        )

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs):
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs):
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs):
        return self.request("DELETE", path, **kwargs)

    def patch_form(self, path: str, fields: dict):
        """PATCH как multipart/form-data — именно так работает форма админки."""
        files = {key: (None, str(value)) for key, value in fields.items()}
        return self.request("PATCH", path, files=files)


class Account:
    """Зарегистрированный пользователь вместе с готовым API-клиентом."""

    def __init__(self, base_url: str, email: str, password: str, token: str, user: dict):
        self.base_url = base_url
        self.email = email
        self.password = password
        self.token = token
        self.user = user
        self.api = Api(base_url, token)

    @property
    def id(self) -> int:
        return int(self.user["id"])

    @property
    def name(self) -> str:
        return self.user.get("name") or ""


class WsClient:
    """Подключение к /ws с токеном и ожидание конкретного события."""

    def __init__(self, base_url: str, token: str, timeout: float = 5.0):
        ws_base = base_url.rstrip("/")
        if ws_base.startswith("https://"):
            ws_base = "wss://" + ws_base[len("https://"):]
        elif ws_base.startswith("http://"):
            ws_base = "ws://" + ws_base[len("http://"):]
        self.socket = websocket.create_connection(
            f"{ws_base}/ws?token={quote(token)}",
            timeout=timeout,
        )
        self.socket.settimeout(timeout)
        hello = json.loads(self.socket.recv())
        if hello.get("type") != "connected":
            raise AssertionError(f"WebSocket не подтвердил подключение: {hello!r}")

    def send(self, chat_id: int, text: str = "", attachment: dict | None = None):
        payload = {"chatId": chat_id, "text": text}
        if attachment:
            payload["attachment"] = attachment
        self.socket.send(json.dumps(payload))

    def receive(self, expected_type: str = "message", timeout: float = 5.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            remaining = max(0.1, deadline - time.time())
            self.socket.settimeout(remaining)
            try:
                raw = self.socket.recv()
            except WebSocketTimeoutException:
                break
            event = json.loads(raw)
            if event.get("type") == expected_type:
                return event
        raise AssertionError(f"Не дождались WebSocket-события {expected_type!r}")

    def close(self):
        try:
            self.socket.close()
        except Exception:
            pass


def create_chat(
    owner: Account,
    chat_type: str = "group",
    name: str = "Тестовая группа",
    members: tuple = (),
    admin_ids: tuple = (),
    description: str | None = None,
) -> dict:
    """Создать чат/группу/канал через REST и вернуть объект чата."""
    payload = {
        "type": chat_type,
        "name": name,
        "memberIds": [member.id for member in members],
        "adminIds": list(admin_ids),
    }
    if description is not None:
        payload["description"] = description
    response = owner.api.post("/api/chats", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["chat"]


def chat_from_list(account: Account, chat_id: int) -> dict:
    """Найти чат в GET /api/chats и заодно проверить, что он виден участнику."""
    response = account.api.get("/api/chats")
    assert response.status_code == 200, response.text
    for chat in response.json()["chats"]:
        if chat["id"] == chat_id:
            return chat
    raise AssertionError(f"Чат {chat_id} не найден у пользователя {account.email}")
