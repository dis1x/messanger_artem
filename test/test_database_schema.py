"""Простые unit-тесты схемы SQLite проекта ART.

Тесты используют только стандартную библиотеку Python и временную базу
в памяти. Рабочий файл back/data/art.sqlite не изменяется.
"""

import re
import sqlite3
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_JS = PROJECT_ROOT / "back" / "database.js"


def load_schema() -> str:
    """Извлечь основную SQL-схему из back/database.js."""
    source = DATABASE_JS.read_text(encoding="utf-8")
    match = re.search(r"database\.exec\(`(.*?)`\)", source, re.DOTALL)
    if match is None:
        raise AssertionError("Не найдена SQL-схема в back/database.js")
    return match.group(1)


class DatabaseSchemaTests(unittest.TestCase):
    """Проверяют базовые ограничения, на которых строится backend."""

    @classmethod
    def setUpClass(cls):
        cls.connection = sqlite3.connect(":memory:")
        cls.connection.execute("PRAGMA foreign_keys = ON")
        cls.connection.executescript(load_schema())

    @classmethod
    def tearDownClass(cls):
        cls.connection.close()

    def setUp(self):
        for table in (
            "attachments",
            "stickers",
            "messages",
            "chat_members",
            "chats",
            "sessions",
            "audit_logs",
            "users",
        ):
            self.connection.execute(f"DELETE FROM {table}")
        self.connection.commit()

    def insert_user(self, email: str = "student@mer.ci.nsu.ru") -> int:
        cursor = self.connection.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, "hash"),
        )
        return int(cursor.lastrowid)

    def test_expected_tables_exist(self):
        rows = self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        tables = {row[0] for row in rows}
        self.assertTrue(
            {
                "users",
                "sessions",
                "chats",
                "chat_members",
                "messages",
                "attachments",
                "stickers",
                "audit_logs",
            }.issubset(tables)
        )

    def test_user_email_is_required_and_unique(self):
        insert = (
            "INSERT INTO users (email, password_hash) VALUES (?, ?)"
        )
        self.connection.execute(insert, ("student@mer.ci.nsu.ru", "hash"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(insert, ("student@mer.ci.nsu.ru", "hash2"))

    def test_user_role_accepts_only_known_values(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?)",
                ("student@mer.ci.nsu.ru", "hash", "moderator"),
            )

    def test_chat_type_accepts_only_known_values(self):
        user_id = self.insert_user()
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                "INSERT INTO chats (type, created_by) VALUES (?, ?)",
                ("unknown", user_id),
            )

    def test_deleting_chat_cascades_to_members_and_messages(self):
        user_id = self.insert_user()
        chat_id = int(
            self.connection.execute(
                "INSERT INTO chats (type, created_by) VALUES (?, ?)",
                ("private", user_id),
            ).lastrowid
        )
        self.connection.execute(
            "INSERT INTO chat_members (chat_id, user_id) VALUES (?, ?)",
            (chat_id, user_id),
        )
        self.connection.execute(
            "INSERT INTO messages (chat_id, author_id, text) VALUES (?, ?, ?)",
            (chat_id, user_id, "Привет"),
        )
        self.connection.execute("DELETE FROM chats WHERE id = ?", (chat_id,))

        members = self.connection.execute(
            "SELECT COUNT(*) FROM chat_members WHERE chat_id = ?",
            (chat_id,),
        ).fetchone()[0]
        messages = self.connection.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id = ?",
            (chat_id,),
        ).fetchone()[0]
        self.assertEqual(members, 0)
        self.assertEqual(messages, 0)

    def test_foreign_key_rejects_message_for_missing_user(self):
        user_id = self.insert_user()
        chat_id = int(
            self.connection.execute(
                "INSERT INTO chats (type, created_by) VALUES (?, ?)",
                ("private", user_id),
            ).lastrowid
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                "INSERT INTO messages (chat_id, author_id, text) VALUES (?, ?, ?)",
                (chat_id, 999, "Сообщение"),
            )


if __name__ == "__main__":
    unittest.main()
