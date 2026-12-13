import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import crypto from 'node:crypto'
import http from 'node:http'
import https from 'node:https'
import express from 'express'
import cors from 'cors'
import bcrypt from 'bcryptjs'
import jwt from 'jsonwebtoken'
import multer from 'multer'
import { WebSocketServer } from 'ws'
import { database } from './database.js'

const app = express()
const port = Number(process.env.PORT || 3000)
const jwtSecret = process.env.JWT_SECRET || 'art-development-secret-change-me'
const emailPattern = /^[^\s@]+@mer\.ci\.nsu\.ru$/i
const adminEmail = 'tarachyovaa@mer.ci.nsu.ru'
const sessionDurationMs = 7 * 24 * 60 * 60 * 1000
const uploadDirectory = process.env.ART_UPLOAD_DIR
  ? path.resolve(process.env.ART_UPLOAD_DIR)
  : path.resolve('uploads')
fs.mkdirSync(uploadDirectory, { recursive: true })
const uploadStorage = multer.diskStorage({
  destination: uploadDirectory,
  filename: (request, file, callback) => {
    const extension = path.extname(file.originalname || '').toLowerCase().replace(/[^.a-z0-9]/g, '').slice(0, 12)
    callback(null, `${crypto.randomUUID()}${extension}`)
  },
})
const upload = multer({ storage: uploadStorage, limits: { fileSize: 25 * 1024 * 1024 } })

function normalizeFileName(name) {
  const original = String(name || 'Файл')
  if (!/[\u0080-\u00ff]/.test(original)) return original
  const decoded = Buffer.from(original, 'latin1').toString('utf8')
  return decoded.includes('\uFFFD') ? original : decoded
}

const mimeExtensions = {
  'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/webp': '.webp',
  'image/bmp': '.bmp', 'image/svg+xml': '.svg',
  'application/pdf': '.pdf', 'application/zip': '.zip', 'application/x-zip-compressed': '.zip',
  'application/vnd.rar': '.rar', 'application/x-rar-compressed': '.rar', 'application/x-7z-compressed': '.7z',
  'text/plain': '.txt', 'application/msword': '.doc',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
  'application/vnd.ms-excel': '.xls',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
  'application/vnd.ms-powerpoint': '.ppt',
  'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
  'video/mp4': '.mp4', 'audio/mpeg': '.mp3',
}

function attachmentExtension(originalName, mimeType) {
  const fromName = path.extname(String(originalName || '')).toLowerCase()
  if (/^\.[a-z0-9]{1,8}$/.test(fromName)) return fromName
  return mimeExtensions[String(mimeType || '').toLowerCase()] || ''
}

function migrateAttachmentFiles() {
  const rows = database.prepare('SELECT id, file_path, original_name, mime_type FROM attachments').all()
  const update = database.prepare('UPDATE attachments SET file_path = ?, original_name = ? WHERE id = ?')
  for (const row of rows) {
    const base = path.basename(String(row.file_path || ''))
    if (!base) continue
    let nextPath = row.file_path
    if (!path.extname(base)) {
      const extension = attachmentExtension(row.original_name, row.mime_type)
      if (extension) {
        const nextName = `${base}${extension}`
        const source = path.join(uploadDirectory, base)
        const target = path.join(uploadDirectory, nextName)
        try {
          if (fs.existsSync(source) && !fs.existsSync(target)) fs.renameSync(source, target)
          if (fs.existsSync(target)) nextPath = `/uploads/${nextName}`
        } catch (error) {
          console.error('ART attachment migration error:', error)
        }
      }
    }
    const normalizedName = normalizeFileName(row.original_name)
    if (nextPath !== row.file_path || normalizedName !== row.original_name) update.run(nextPath, normalizedName, row.id)
  }
}

migrateAttachmentFiles()

app.use(cors({ origin: true, credentials: true }))
app.use(express.json({ limit: '1mb' }))
app.use('/uploads', express.static(uploadDirectory))

function hashToken(token) { 
  return crypto.createHash('sha256').update(token).digest('hex') 
}
function issueToken(user) { 
  return jwt.sign({ sub: user.id, role: user.role, email: user.email }, jwtSecret, { expiresIn: '7d', jwtid: crypto.randomUUID() }) 
}
function createSession(user, token) {
  const expiresAt = new Date(Date.now() + sessionDurationMs).toISOString()
  database.prepare('INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)').run(user.id, hashToken(token), expiresAt)
  return expiresAt
}
function publicUser(user) { 
  return { 
    id: user.id, email: user.email, role: user.role,
    name: user.name, avatarPath: user.avatar_path, 
    status: user.status, studyGroup: user.study_group 
  } 
}
function auth(request, response, next) {
  const header = request.headers.authorization || ''
  const token = header.startsWith('Bearer ') ? header.slice(7) : ''
  try {
    request.user = jwt.verify(token, jwtSecret)
    const session = database.prepare('SELECT id, expires_at FROM sessions WHERE token_hash = ?').get(hashToken(token))
    if (!session || new Date(session.expires_at).getTime() <= Date.now()) {
      if (session) database.prepare('DELETE FROM sessions WHERE id = ?').run(session.id)
      return response.status(401).json({ error: 'Сессия завершена. Войдите снова.' })
    }
    const currentUser = database.prepare('SELECT id, email, role FROM users WHERE id = ?').get(request.user.sub)
    if (!currentUser) return response.status(401).json({ error: 'Учётная запись не найдена' })
    request.user = { ...request.user, email: currentUser.email, role: currentUser.role }
    request.token = token
    next()
  } catch { response.status(401).json({ error: 'Требуется авторизация' }) }
}

app.get('/api/health', (_request, response) => response.json({ name: 'ART', database: 'ready', websocket: 'ready' }))

app.post('/api/auth/register', async (request, response) => {
  const { email, password, name = '', role = 'student', studyGroup = null } = request.body || {}
  const normalizedEmail = typeof email === 'string' ? email.trim().toLowerCase() : ''
  if (!emailPattern.test(normalizedEmail) || typeof password !== 'string' || password.length < 8) 
    return response.status(400).json({ error: 'Введите учебную почту вида name@mer.ci.nsu.ru и пароль минимум из 8 символов' })
  if (!['student', 'teacher'].includes(role) && normalizedEmail !== adminEmail) 
    return response.status(400).json({ error: 'Недопустимая роль' })
  try {
    const hash = await bcrypt.hash(password, 12)
    const actualRole = normalizedEmail === adminEmail ? 'admin' : role
    const result = database.prepare('INSERT INTO users (email, password_hash, role, name, study_group) VALUES (?, ?, ?, ?, ?)').run(normalizedEmail, hash, actualRole, name, studyGroup)
    const user = database.prepare('SELECT * FROM users WHERE id = ?').get(result.lastInsertRowid)
    const token = issueToken(user)
    createSession(user, token)
    response.status(201).json({ token, user: publicUser(user) })
  } catch (error) {
    console.error('ART registration error:', error)
    if (error.code === 'SQLITE_CONSTRAINT_UNIQUE') 
      return response.status(409).json({ error: 'Аккаунт с такой почтой уже существует. Войдите в него.' })
    response.status(500).json({ error: 'Ошибка базы данных при создании аккаунта' })
  }
})

app.post('/api/auth/login', async (request, response) => {
  const { email, password } = request.body || {}
  const normalizedEmail = typeof email === 'string' ? email.trim().toLowerCase() : ''
  if (!emailPattern.test(normalizedEmail) || typeof password !== 'string') return response.status(400).json({ error: 'Введите учебную почту вида name@mer.ci.nsu.ru' })
  let user = database.prepare('SELECT * FROM users WHERE email = ?').get(normalizedEmail)
  if (!user || !(await bcrypt.compare(password, user.password_hash))) return response.status(401).json({ error: 'Неверная почта или пароль' })
  if (normalizedEmail === adminEmail && user.role !== 'admin') {
    database.prepare("UPDATE users SET role = 'admin' WHERE id = ?").run(user.id)
    user = database.prepare('SELECT * FROM users WHERE id = ?').get(user.id)
  }
  if (user.must_reset_password) {
    const resetToken = jwt.sign({ sub: user.id, purpose: 'password-reset' }, jwtSecret, { expiresIn: '15m' })
    return response.status(409).json({ error: 'Требуется новый пароль', requiresPasswordReset: true, resetToken })
  }
  const token = issueToken(user)
  createSession(user, token)
  response.json({ token, user: publicUser(user) })
})

app.post('/api/auth/reset-password', async (request, response) => {
  const { resetToken, password, confirmPassword } = request.body || {}
  if (typeof password !== 'string' || password.length < 8 || password !== confirmPassword) {
    return response.status(400).json({ error: 'Пароли должны совпадать и содержать минимум 8 символов' })
  }
  try {
    const claims = jwt.verify(String(resetToken || ''), jwtSecret)
    if (claims.purpose !== 'password-reset') throw new Error('Invalid reset token')
    const hash = await bcrypt.hash(password, 12)
    database.prepare('UPDATE users SET password_hash = ?, must_reset_password = 0 WHERE id = ?').run(hash, claims.sub)
    const user = database.prepare('SELECT * FROM users WHERE id = ?').get(claims.sub)
    const token = issueToken(user)
    createSession(user, token)
    response.json({ token, user: publicUser(user) })
  } catch {
    response.status(401).json({ error: 'Запрос сброса пароля больше не действителен. Войдите повторно.' })
  }
})

app.post('/api/auth/logout', auth, (request, response) => {
  database.prepare('DELETE FROM sessions WHERE token_hash = ?').run(hashToken(request.token))
  response.status(204).end()
})

app.get('/api/me', auth, (request, response) => {
  let user = database.prepare('SELECT * FROM users WHERE id = ?').get(request.user.sub)
  if (user?.email.toLowerCase() === adminEmail && user.role !== 'admin') {
    database.prepare("UPDATE users SET role = 'admin' WHERE id = ?").run(user.id)
    user = database.prepare('SELECT * FROM users WHERE id = ?').get(user.id)
  }
  response.json({ user: user ? publicUser(user) : null })
})

app.patch('/api/me', auth, async (request, response) => {
  const name = typeof request.body?.name === 'string' ? request.body.name.trim() : ''
  if (!name || name.length > 80) return response.status(400).json({ error: 'Ник должен содержать от 1 до 80 символов' })
  database.prepare('UPDATE users SET name = ? WHERE id = ?').run(name, request.user.sub)
  const user = database.prepare('SELECT * FROM users WHERE id = ?').get(request.user.sub)
  response.json({ user: publicUser(user) })
})

app.post('/api/me/avatar', auth, upload.single('avatar'), (request, response) => {
  if (!request.file) return response.status(400).json({ error: 'Изображение не выбрано' })
  const avatarPath = `/uploads/${request.file.filename}`
  database.prepare('UPDATE users SET avatar_path = ? WHERE id = ?').run(avatarPath, request.user.sub)
  const user = database.prepare('SELECT * FROM users WHERE id = ?').get(request.user.sub)
  response.json({ user: publicUser(user) })
})

app.get('/api/users', auth, (request, response) => {
  const query = String(request.query.search || '').trim()
  const users = query ? database.prepare('SELECT id, email, role, name, avatar_path, status, study_group FROM users WHERE name LIKE ? OR email LIKE ? ORDER BY name').all(`%${query}%`, `%${query}%`) : database.prepare('SELECT id, email, role, name, avatar_path, status, study_group FROM users ORDER BY name').all()
  response.json({ users })
})

app.patch('/api/admin/users/:userId', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const { role, name } = request.body || {}
  if (!['student', 'teacher', 'admin'].includes(role)) return response.status(400).json({ error: 'Недопустимая роль' })
  if (role === 'admin' && request.user.email.toLowerCase() !== adminEmail) return response.status(403).json({ error: 'Назначать администраторов может только главный администратор' })
  const result = database.prepare('UPDATE users SET role = ?, name = ? WHERE id = ?').run(role, typeof name === 'string' ? name.trim() : '', Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  response.json({ user: database.prepare('SELECT id, email, role, name, avatar_path, status, study_group FROM users WHERE id = ?').get(Number(request.params.userId)) })
})

app.patch('/api/admin/users/:userId/password', auth, async (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const { password } = request.body || {}
  if (typeof password !== 'string' || password.length < 8) return response.status(400).json({ error: 'Пароль должен содержать минимум 8 символов' })
  const hash = await bcrypt.hash(password, 12)
  const result = database.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(hash, Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  database.prepare('DELETE FROM sessions WHERE user_id = ?').run(Number(request.params.userId))
  response.status(204).end()
})

app.post('/api/admin/users/:userId/reset-password', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const userId = Number(request.params.userId)
  const result = database.prepare('UPDATE users SET must_reset_password = 1 WHERE id = ?').run(userId)
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  database.prepare('DELETE FROM sessions WHERE user_id = ?').run(userId)
  response.status(204).end()
})

app.delete('/api/admin/users/:userId/avatar', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const result = database.prepare('UPDATE users SET avatar_path = NULL WHERE id = ?').run(Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  response.status(204).end()
})

app.get('/api/admin/logs', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  response.json({ logs: database.prepare('SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 100').all() })
})

app.get('/api/admin/backup', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const backupDirectory = process.env.ART_DATA_DIR
    ? path.join(path.resolve(process.env.ART_DATA_DIR), 'backups')
    : path.join(path.dirname(fileURLToPath(import.meta.url)), 'data', 'backups')
  fs.mkdirSync(backupDirectory, { recursive: true })
  const backupPath = path.join(backupDirectory, `art-${Date.now()}.sqlite`)
  database.backup(backupPath).then(() => {
    if (!fs.existsSync(backupPath)) throw new Error('Backup file was not created')
    response.download(backupPath, path.basename(backupPath))
  }).catch((error) => {
    console.error('ART backup error:', error)
    if (!response.headersSent) response.status(500).json({ error: 'Не удалось создать резервную копию' })
  })
})

app.get('/api/chats', auth, (request, response) => {
  const chats = database.prepare(`
    SELECT c.*, cm.member_role,
      (SELECT COUNT(*) FROM messages m WHERE m.chat_id = c.id AND m.author_id != ? AND m.deleted = 0
        AND m.id > cm.last_read_message_id) AS unread_count,
      (SELECT CASE WHEN m.deleted = 1 THEN 'Сообщение удалено' WHEN m.text != '' THEN m.text WHEN EXISTS (SELECT 1 FROM attachments a WHERE a.message_id = m.id) THEN '📎 Файл' ELSE '' END FROM messages m WHERE m.chat_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_message,
      (SELECT m.created_at FROM messages m WHERE m.chat_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_message_at
    FROM chats c JOIN chat_members cm ON cm.chat_id = c.id
    WHERE cm.user_id = ? ORDER BY COALESCE(last_message_at, c.created_at) DESC
  `).all(request.user.sub, request.user.sub)
  response.json({ chats })
})

app.post('/api/chats/:chatId/read', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const result = database.prepare("UPDATE chat_members SET last_read_at = strftime('%Y-%m-%dT%H:%M:%fZ','now'), last_read_message_id = COALESCE((SELECT MAX(id) FROM messages WHERE chat_id = ?), last_read_message_id) WHERE chat_id = ? AND user_id = ?").run(chatId, chatId, request.user.sub)
  if (!result.changes) return response.status(403).json({ error: 'Нет доступа к этому чату' })
  response.status(204).end()
})

function withAttachments(rows, chatId) {
  if (!rows.length) return rows
  const files = database.prepare(`
    SELECT a.id, a.message_id, a.file_path, a.original_name, a.size, a.mime_type
    FROM attachments a JOIN messages m ON m.id = a.message_id
    WHERE m.chat_id = ? ORDER BY a.id
  `).all(chatId)
  const byMessage = new Map()
  for (const file of files) {
    const list = byMessage.get(file.message_id) || []
    list.push({ id: file.id, path: file.file_path, name: normalizeFileName(file.original_name), size: file.size, type: file.mime_type })
    byMessage.set(file.message_id, list)
  }
  return rows.map((row) => ({ ...row, attachments: byMessage.get(row.id) || [] }))
}

app.get('/api/chats/:chatId/messages', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const member = database.prepare('SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?').get(chatId, request.user.sub)
  if (!member) return response.status(403).json({ error: 'Нет доступа к этому чату' })
  const messages = database.prepare(`
    SELECT m.id, m.chat_id, m.author_id, CASE WHEN m.deleted = 1 THEN 'Сообщение удалено' ELSE m.text END AS text, m.status, m.edited, m.deleted, m.pinned, m.created_at,
           u.name AS author_name, u.email AS author_email
    FROM messages m
    JOIN users u ON u.id = m.author_id
    WHERE m.chat_id = ? AND m.deleted = 0
    ORDER BY m.created_at ASC, m.id ASC
  `).all(chatId)
  const pinnedMessages = database.prepare(`
    SELECT m.id, m.chat_id, m.author_id, CASE WHEN m.deleted = 1 THEN 'Сообщение удалено' ELSE m.text END AS text, m.status, m.edited, m.deleted, m.pinned, m.created_at,
           u.name AS author_name, u.email AS author_email
    FROM messages m JOIN users u ON u.id = m.author_id
    WHERE m.chat_id = ? AND m.pinned = 1 AND m.deleted = 0 ORDER BY m.created_at ASC, m.id ASC
  `).all(chatId)
  response.json({ messages: withAttachments(messages, chatId), pinnedMessages: withAttachments(pinnedMessages, chatId) })
})

app.patch('/api/chats/:chatId', auth, upload.single('avatar'), (request, response) => {
  const chatId = Number(request.params.chatId)
  const chat = database.prepare('SELECT * FROM chats WHERE id = ?').get(chatId)
  if (!chat) return response.status(404).json({ error: 'Чат не найден' })
  const isOwner = chat.created_by === request.user.sub
  const membership = database.prepare('SELECT member_role FROM chat_members WHERE chat_id = ? AND user_id = ?').get(chatId, request.user.sub)
  const isChatAdmin = Boolean(membership && ['owner', 'admin'].includes(membership.member_role))
  if (!isOwner && !isChatAdmin && request.user.role !== 'admin') return response.status(403).json({ error: 'Изменять чат может только владелец, администратор чата или администратор системы' })
  const requestedName = typeof request.body?.name === 'string' ? request.body.name.trim() : ''
  const name = requestedName || chat.name
  const description = typeof request.body?.description === 'string' ? request.body.description.trim().slice(0, 160) : chat.description
  const schedule = typeof request.body?.schedule === 'string' ? request.body.schedule.trim().slice(0, 160) : chat.schedule
  const discipline = typeof request.body?.discipline === 'string' ? request.body.discipline.trim() : chat.discipline
  const studyGroup = typeof request.body?.studyGroup === 'string' ? request.body.studyGroup.trim() : chat.study_group
  if (!name && chat.type !== 'private') return response.status(400).json({ error: 'Название должно содержать от 1 до 120 символов' })
  if (name && name.length > 120) return response.status(400).json({ error: 'Название должно содержать от 1 до 120 символов' })
  const avatarPath = request.file ? `/uploads/${request.file.filename}` : chat.avatar_path || null
  database.prepare('UPDATE chats SET name = ?, description = ?, schedule = ?, discipline = ?, study_group = ?, avatar_path = ? WHERE id = ?').run(name, description, schedule, discipline, studyGroup, avatarPath, chatId)
  if (request.user.role === 'admin' || isOwner) {
    const parseIds = (value) => {
      if (Array.isArray(value)) return value.map(Number)
      if (typeof value !== 'string') return []
      try { const ids = JSON.parse(value); return Array.isArray(ids) ? ids.map(Number) : [] } catch { return [] }
    }
    const memberIds = parseIds(request.body?.memberIds)
    const adminIds = new Set(parseIds(request.body?.adminIds))
    if (memberIds.length) {
      const setRole = database.prepare('UPDATE chat_members SET member_role = ? WHERE chat_id = ? AND user_id = ?')
      for (const userId of memberIds) setRole.run(userId === chat.created_by ? 'owner' : adminIds.has(userId) ? 'admin' : 'member', chatId, userId)
    }
  }
  const updatedChat = database.prepare('SELECT * FROM chats WHERE id = ?').get(chatId)
  broadcastChat(updatedChat)
  response.json({ chat: updatedChat })
})

function broadcastChat(chat, type = 'chat-updated') {
  if (!chat?.id) return
  for (const [peer, peerUser] of clients) {
    if (peer.readyState !== 1) continue
    const member = database.prepare('SELECT member_role FROM chat_members WHERE chat_id = ? AND user_id = ?').get(chat.id, peerUser.sub)
    if (member) peer.send(JSON.stringify({ type, chat: { ...chat, member_role: member.member_role } }))
  }
}

app.delete('/api/chats/:chatId/avatar', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const chat = database.prepare('SELECT id, created_by FROM chats WHERE id = ?').get(chatId)
  if (!chat) return response.status(404).json({ error: 'Чат не найден' })
  const membership = database.prepare('SELECT member_role FROM chat_members WHERE chat_id = ? AND user_id = ?').get(chatId, request.user.sub)
  const isChatAdmin = Boolean(membership && ['owner', 'admin'].includes(membership.member_role))
  if (chat.created_by !== request.user.sub && !isChatAdmin && request.user.role !== 'admin') return response.status(403).json({ error: 'Изменять чат может только владелец, администратор чата или администратор системы' })
  database.prepare('UPDATE chats SET avatar_path = NULL WHERE id = ?').run(chatId)
  response.status(204).end()
})

app.delete('/api/chats/:chatId', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const chat = database.prepare('SELECT id, created_by FROM chats WHERE id = ?').get(chatId)
  if (!chat) return response.status(404).json({ error: 'Чат не найден' })
  if (chat.created_by !== request.user.sub && request.user.role !== 'admin') return response.status(403).json({ error: 'Удалить чат может только владелец или администратор' })
  database.prepare('DELETE FROM chats WHERE id = ?').run(chatId)
  response.status(204).end()
})

app.post('/api/messages/:messageId/pin', auth, (request, response) => {
  const messageId = Number(request.params.messageId)
  const message = database.prepare('SELECT m.*, c.created_by, c.type FROM messages m JOIN chats c ON c.id = m.chat_id WHERE m.id = ?').get(messageId)
  if (!message) return response.status(404).json({ error: 'Сообщение не найдено' })
  const member = database.prepare('SELECT member_role FROM chat_members WHERE chat_id = ? AND user_id = ?').get(message.chat_id, request.user.sub)
  if (!member) return response.status(403).json({ error: 'Нет доступа к этому чату' })
  if (message.type !== 'private' && !['owner', 'admin'].includes(member.member_role)) return response.status(403).json({ error: 'Закреплять сообщения могут только владелец и администраторы' })
  database.prepare('UPDATE messages SET pinned = CASE pinned WHEN 1 THEN 0 ELSE 1 END WHERE id = ?').run(messageId)
  response.json({ pinned: Boolean(database.prepare('SELECT pinned FROM messages WHERE id = ?').get(messageId).pinned) })
})

app.delete('/api/messages/:messageId', auth, (request, response) => {
  const messageId = Number(request.params.messageId)
  const message = database.prepare('SELECT id, author_id, chat_id FROM messages WHERE id = ?').get(messageId)
  if (!message) return response.status(404).json({ error: 'Сообщение не найдено' })
  const member = database.prepare('SELECT member_role FROM chat_members WHERE chat_id = ? AND user_id = ?').get(message.chat_id, request.user.sub)
  const canModerate = member && ['owner', 'admin'].includes(member.member_role)
  if (message.author_id !== request.user.sub && request.user.role !== 'admin' && !canModerate) return response.status(403).json({ error: 'Удалять можно только свои сообщения' })
  database.prepare("UPDATE messages SET deleted = 1, text = '' WHERE id = ?").run(messageId)
  response.status(204).end()
})

app.patch('/api/messages/:messageId', auth, (request, response) => {
  const messageId = Number(request.params.messageId)
  const text = typeof request.body?.text === 'string' ? request.body.text.trim() : ''
  if (!text || text.length > 10000) return response.status(400).json({ error: 'Текст сообщения должен содержать от 1 до 10000 символов' })
  const message = database.prepare('SELECT id, author_id FROM messages WHERE id = ?').get(messageId)
  if (!message) return response.status(404).json({ error: 'Сообщение не найдено' })
  if (message.author_id !== request.user.sub && request.user.role !== 'admin') return response.status(403).json({ error: 'Изменять можно только свои сообщения' })
  database.prepare('UPDATE messages SET text = ?, edited = 1 WHERE id = ?').run(text, messageId)
  const updated = database.prepare(`
    SELECT m.id, m.chat_id, m.author_id, m.text, m.status, m.edited, m.deleted, m.pinned, m.created_at,
           u.name AS author_name, u.email AS author_email
    FROM messages m JOIN users u ON u.id = m.author_id WHERE m.id = ?
  `).get(messageId)
  response.json({ message: updated })
})

app.get('/api/admin/users/:userId/chats', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const chats = database.prepare('SELECT c.* FROM chats c JOIN chat_members cm ON cm.chat_id = c.id WHERE cm.user_id = ? ORDER BY c.created_at DESC').all(Number(request.params.userId))
  response.json({ chats })
})

app.get('/api/admin/chats/:chatId/members', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const chatId = Number(request.params.chatId)
  const members = database.prepare(`
    SELECT u.id, u.name, u.email, u.avatar_path, u.role AS user_role, cm.member_role
    FROM chat_members cm JOIN users u ON u.id = cm.user_id
    WHERE cm.chat_id = ? ORDER BY cm.member_role, u.name
  `).all(chatId)
  response.json({ members })
})

app.get('/api/admin/chats', auth, (request, response) => {
  if (request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const chats = request.query.userId
    ? database.prepare('SELECT c.* FROM chats c JOIN chat_members cm ON cm.chat_id = c.id WHERE cm.user_id = ? ORDER BY c.created_at DESC').all(Number(request.query.userId))
    : database.prepare('SELECT * FROM chats ORDER BY created_at DESC').all()
  response.json({ chats })
})

app.post('/api/chats', auth, (request, response) => {
  const { type, name = null, discipline = null, studyGroup = null, description = null, schedule = null, memberIds = [], adminIds = [] } = request.body || {}
  if (!['private', 'group', 'channel'].includes(type)) return response.status(400).json({ error: 'Недопустимый тип чата' })
  if (!Array.isArray(memberIds) || memberIds.length === 0) return response.status(400).json({ error: 'Выберите хотя бы одного участника' })
  if (type === 'channel' && !['teacher', 'admin'].includes(request.user.role)) return response.status(403).json({ error: 'Канал может создать только преподаватель' })
  const chat = database.transaction(() => {
    const result = database.prepare('INSERT INTO chats (type, name, discipline, study_group, description, schedule, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)').run(type, name, discipline, studyGroup, description, schedule, request.user.sub)
    const member = database.prepare('INSERT INTO chat_members (chat_id, user_id, member_role) VALUES (?, ?, ?)')
    member.run(result.lastInsertRowid, request.user.sub, 'owner')
    const admins = new Set(adminIds.map(Number))
    for (const userId of new Set(memberIds.map(Number).filter((userId) => userId > 0 && userId !== request.user.sub))) member.run(result.lastInsertRowid, userId, admins.has(userId) ? 'admin' : 'member')
    return database.prepare('SELECT * FROM chats WHERE id = ?').get(result.lastInsertRowid)
  })()
  broadcastChat(chat, 'chat-created')
  response.status(201).json({ chat })
})

app.post('/api/uploads', auth, upload.single('file'), (request, response) => {
  if (!request.file) return response.status(400).json({ error: 'Файл не передан' })
  response.status(201).json({ attachment: { path: `/uploads/${request.file.filename}`, name: normalizeFileName(request.file.originalname), size: request.file.size, type: request.file.mimetype } })
})

const server = process.env.HTTPS_KEY && process.env.HTTPS_CERT ? https.createServer({ key: fs.readFileSync(process.env.HTTPS_KEY), cert: fs.readFileSync(process.env.HTTPS_CERT) }, app) : http.createServer(app)
const websocket = new WebSocketServer({ server, path: '/ws' })
const clients = new Map()
setInterval(() => {
  database.prepare('DELETE FROM sessions WHERE expires_at <= ?').run(new Date().toISOString())
}, 60 * 60 * 1000).unref()
websocket.on('connection', (socket, request) => {
  try {
    const token = new URL(request.url, 'http://localhost').searchParams.get('token')
    const user = jwt.verify(token || '', jwtSecret)
    clients.set(socket, user)
    socket.send(JSON.stringify({ type: 'connected', name: 'ART' }))
    socket.on('message', (raw) => {
      let message
      try { message = JSON.parse(raw.toString()) } catch { return }
      const text = String(message.text || '').trim().slice(0, 10000)
      let attachment = null
      if (message.attachment && typeof message.attachment === 'object') {
        const attachmentPath = String(message.attachment.path || '')
        if (attachmentPath.startsWith('/uploads/') && fs.existsSync(path.join(uploadDirectory, path.basename(attachmentPath)))) {
          attachment = {
            path: attachmentPath,
            name: normalizeFileName(String(message.attachment.name || 'Файл')).slice(0, 200),
            size: Number(message.attachment.size) || 0,
            type: String(message.attachment.type || '').slice(0, 120),
          }
        }
      }
      const payload = { type: 'message', chatId: Number(message.chatId), text, authorId: user.sub, createdAt: new Date().toISOString(), attachment }
      if (payload.chatId && (payload.text || payload.attachment)) {
        const member = database.prepare('SELECT cm.member_role, c.type, c.created_by FROM chat_members cm JOIN chats c ON c.id = cm.chat_id WHERE cm.chat_id = ? AND cm.user_id = ?').get(payload.chatId, user.sub)
        if (!member) return
        if (member.type === 'channel' && member.member_role !== 'owner' && member.member_role !== 'admin') {
          socket.send(JSON.stringify({ type: 'error', error: 'В этот канал могут писать только владелец и администраторы' }))
          return
        }
        const result = database.prepare('INSERT INTO messages (chat_id, author_id, text, status, created_at) VALUES (?, ?, ?, ?, ?)').run(payload.chatId, payload.authorId, payload.text, 'sent', payload.createdAt)
        payload.messageId = result.lastInsertRowid
        if (payload.attachment) {
          database.prepare('INSERT INTO attachments (message_id, file_path, original_name, size, mime_type) VALUES (?, ?, ?, ?, ?)').run(payload.messageId, payload.attachment.path, payload.attachment.name, payload.attachment.size, payload.attachment.type)
        }
        payload.authorName = database.prepare('SELECT name FROM users WHERE id = ?').get(user.sub)?.name || user.email
        for (const [peer, peerUser] of clients) {
          if (peer.readyState !== 1) continue
          const peerIsMember = database.prepare('SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?').get(payload.chatId, peerUser.sub)
          if (peerIsMember) peer.send(JSON.stringify(payload))
        }
        return
      }
    })
    socket.on('close', () => clients.delete(socket))
  } catch { socket.close(1008, 'Unauthorized') }
})

server.listen(port, "0.0.0.0",() => console.log(`ART server listening on port ${port}`))
