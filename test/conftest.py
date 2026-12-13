"""Общие pytest-fixture для автотестов ART.

Тесты работают с отдельной копией backend: временная папка данных, временная
папка uploads и свободный порт. Поэтому рабочие файлы back/data/art.sqlite и
back/uploads не изменяются.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from art_helpers import Account, Api, WsClient  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "back"
FRONTEND_DIR = PROJECT_ROOT / "messanger"

ADMIN_EMAIL = "tarachyovaa@mer.ci.nsu.ru"
ADMIN_PASSWORD = "AdminPass123!"
DEFAULT_PASSWORD = "Password123!"


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "selenium: браузерный тест Selenium (нужны frontend, backend и браузер)",
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_http(url: str, proc: subprocess.Popen | None = None, timeout: float = 60) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"Процесс завершился с кодом {proc.returncode} до запуска {url}")
        try:
            response = requests.get(url, timeout=1)
            if response.status_code < 500:
                return
        except requests.RequestException as error:
            last_error = error
        time.sleep(0.25)
    raise RuntimeError(f"Не дождались {url}: {last_error}")


def _terminate(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


@pytest.fixture(scope="session")
def backend(tmp_path_factory):
    """Запустить отдельный backend на свободном порту с временной SQLite."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js не найден в PATH")
    if not (BACKEND_DIR / "node_modules").exists():
        pytest.skip("Нет back/node_modules. Выполните: cd back && npm install")

    data_dir = tmp_path_factory.mktemp("art-data")
    uploads_dir = tmp_path_factory.mktemp("art-uploads")
    logs_dir = tmp_path_factory.mktemp("art-logs")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    log_path = logs_dir / "backend.log"
    log_file = log_path.open("w", encoding="utf-8")

    environment = os.environ.copy()
    environment.update(
        {
            "PORT": str(port),
            "ART_DATA_DIR": str(data_dir),
            "ART_UPLOAD_DIR": str(uploads_dir),
            "JWT_SECRET": "art-pytest-secret",
        }
    )
    process = subprocess.Popen(
        [node, "index.js"],
        cwd=str(BACKEND_DIR),
        env=environment,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    try:
        _wait_http(f"{base_url}/api/health", proc=process, timeout=90)
    except Exception:
        _terminate(process)
        log_file.close()
        raise
    yield {
        "base_url": base_url,
        "port": port,
        "data_dir": data_dir,
        "uploads_dir": uploads_dir,
        "log_path": log_path,
    }
    _terminate(process)
    log_file.close()


@pytest.fixture
def api(backend) -> Api:
    return Api(backend["base_url"])


@pytest.fixture
def new_account(backend):
    """Фабрика зарегистрированных пользователей с уникальной учебной почтой."""
    counter = {"value": 0}

    def _new(
        role: str = "student",
        name: str | None = None,
        password: str = DEFAULT_PASSWORD,
        email: str | None = None,
    ) -> Account:
        counter["value"] += 1
        suffix = uuid.uuid4().hex[:10]
        email = email or f"art{counter['value']}{suffix}@mer.ci.nsu.ru"
        name = name or f"Тестовый пользователь {suffix}"
        response = Api(backend["base_url"]).post(
            "/api/auth/register",
            auth=False,
            json={"email": email, "password": password, "name": name, "role": role},
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        return Account(
            backend["base_url"],
            email=email,
            password=password,
            token=payload["token"],
            user=payload["user"],
        )

    return _new


@pytest.fixture(scope="session")
def main_admin(backend) -> Account:
    """Главный администратор с фиксированной почтой из ТЗ."""
    client = Api(backend["base_url"])
    payload = {
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD,
        "name": "Главный администратор",
    }
    response = client.post("/api/auth/register", auth=False, json=payload)
    if response.status_code == 409:
        response = client.post(
            "/api/auth/login",
            auth=False,
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
    assert response.status_code in (200, 201), response.text
    data = response.json()
    account = Account(
        backend["base_url"],
        email=ADMIN_EMAIL,
        password=ADMIN_PASSWORD,
        token=data["token"],
        user=data["user"],
    )
    assert account.user["role"] == "admin"
    return account


@pytest.fixture
def promote(main_admin):
    """Повысить пользователя до роли через API главного администратора."""

    def _promote(account: Account, role: str = "admin", name: str | None = None) -> dict:
        response = main_admin.api.patch(
            f"/api/admin/users/{account.id}",
            json={"role": role, "name": name or account.name},
        )
        assert response.status_code == 200, response.text
        updated = response.json()["user"]
        account.user.update(updated)
        return updated

    return _promote


@pytest.fixture
def ws_factory(backend):
    """Создать WebSocket-клиенты и гарантированно закрыть их после теста."""
    clients: list[WsClient] = []

    def _connect(account: Account) -> WsClient:
        client = WsClient(backend["base_url"], account.token)
        clients.append(client)
        return client

    yield _connect
    for client in clients:
        client.close()


@pytest.fixture(scope="session")
def web_app(backend, tmp_path_factory):
    """Запустить Vite dev server, проксирующий запросы в тестовый backend."""
    if not shutil.which("node"):
        pytest.skip("Node.js не найден в PATH")
    if not (FRONTEND_DIR / "node_modules").exists():
        pytest.skip("Нет messanger/node_modules. Выполните: cd messanger && npm install")

    port = _free_port()
    logs_dir = tmp_path_factory.mktemp("art-frontend-logs")
    log_path = logs_dir / "frontend.log"
    log_file = log_path.open("w", encoding="utf-8")
    environment = os.environ.copy()
    environment["ART_API_TARGET"] = backend["base_url"]
    command = [
        os.environ.get("COMSPEC", "cmd.exe"),
        "/c",
        "npm",
        "run",
        "dev",
        "--",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--strictPort",
    ]
    process = subprocess.Popen(
        command,
        cwd=str(FRONTEND_DIR),
        env=environment,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_http(base_url, proc=process, timeout=120)
    except Exception:
        _terminate(process)
        log_file.close()
        raise
    yield {"base_url": base_url, "port": port}
    _terminate(process)
    log_file.close()


@pytest.fixture
def driver(web_app):
    """Браузер для Selenium. Chrome, при его отсутствии — Edge."""
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options as ChromeOptions
        from selenium.webdriver.edge.options import Options as EdgeOptions
    except ImportError:
        pytest.skip("Selenium не установлен: python -m pip install -r test/requirements.txt")

    headless = os.environ.get("ART_HEADLESS", "1") != "0"
    common_arguments = ["--window-size=1440,1000", "--disable-gpu"]
    if headless:
        common_arguments.append("--headless=new")

    browser = None
    errors: list[str] = []
    for name, options_class in (("chrome", ChromeOptions), ("edge", EdgeOptions)):
        if os.environ.get("ART_BROWSER") and os.environ["ART_BROWSER"] != name:
            continue
        options = options_class()
        for argument in common_arguments:
            options.add_argument(argument)
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        try:
            browser = getattr(webdriver, name.capitalize())(options=options)
            break
        except Exception as error:  # браузера или драйвера нет
            errors.append(f"{name}: {error}")

    if browser is None:
        pytest.skip(
            "Не удалось запустить Chrome/Edge для Selenium. "
            "Установите браузер или задайте ART_BROWSER=chrome|edge. "
            + " | ".join(errors)
        )

    browser.set_page_load_timeout(40)
    browser.implicitly_wait(0)
    yield browser
    browser.quit()
