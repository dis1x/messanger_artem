import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import Database from 'better-sqlite3'

const dataDirectory = process.env.ART_DATA_DIR
  ? path.resolve(process.env.ART_DATA_DIR)
  : path.join(path.dirname(fileURLToPath(import.meta.url)), 'data')
fs.mkdirSync(dataDirectory, { recursive: true })
const databaseFile = path.join(dataDirectory, 'art.sqlite')

// better-sqlite3 создаёт файл art.sqlite автоматически при первом запуске.
// INSERT-запросов здесь нет: база создаётся пустой, только со схемой таблиц.
export const database = new Database(databaseFile)
database.pragma('foreign_keys = ON')
database.pragma('journal_mode = WAL')

database.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'teacher', 'admin')),
    name TEXT NOT NULL DEFAULT '',
    avatar_path TEXT,
    status TEXT NOT NULL DEFAULT 'offline',
    study_group TEXT,
    description TEXT,
    schedule TEXT,
    must_reset_password INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL CHECK (type IN ('private', 'group', 'channel')),
    name TEXT,
    discipline TEXT,
    study_group TEXT,
    avatar_path TEXT,
    created_by INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS chat_members (
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    member_role TEXT NOT NULL DEFAULT 'member',
    last_read_at TEXT,
    last_read_message_id INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, user_id)
  );
  CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(id),
    text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'sent',
    edited INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS attachments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    original_name TEXT NOT NULL,
    size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS stickers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    sticker_path TEXT NOT NULL,
    sticker_set TEXT
  );
  CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    metadata TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
`)

try { database.exec('ALTER TABLE chats ADD COLUMN avatar_path TEXT') } catch (error) {
  if (!String(error.message).includes('duplicate column name')) throw error
}
try { database.exec('ALTER TABLE users ADD COLUMN must_reset_password INTEGER NOT NULL DEFAULT 0') } catch (error) {
  if (!String(error.message).includes('duplicate column name')) throw error
}
try { database.exec('ALTER TABLE chat_members ADD COLUMN last_read_at TEXT') } catch (error) {
  if (!String(error.message).includes('duplicate column name')) throw error
}
try { database.exec('ALTER TABLE chats ADD COLUMN description TEXT') } catch (error) {
  if (!String(error.message).includes('duplicate column name')) throw error
}
try { database.exec('ALTER TABLE chats ADD COLUMN schedule TEXT') } catch (error) {
  if (!String(error.message).includes('duplicate column name')) throw error
}
const chatMemberColumns = database.prepare('PRAGMA table_info(chat_members)').all().map((column) => column.name)
if (!chatMemberColumns.includes('last_read_message_id')) {
  database.exec('ALTER TABLE chat_members ADD COLUMN last_read_message_id INTEGER NOT NULL DEFAULT 0')
  database.exec(`
    UPDATE chat_members
    SET last_read_message_id = COALESCE((SELECT MAX(id) FROM messages WHERE messages.chat_id = chat_members.chat_id), 0)
  `)
}
database.exec(`
  UPDATE chat_members
  SET member_role = 'owner'
  WHERE member_role != 'owner'
    AND user_id = (SELECT created_by FROM chats WHERE chats.id = chat_members.chat_id)
`)

console.log(`ART SQLite database: ${databaseFile}`)
