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
const uploadDirectory = path.resolve('uploads')
fs.mkdirSync(uploadDirectory, { recursive: true })
const upload = multer({ dest: uploadDirectory, limits: { fileSize: 25 * 1024 * 1024 } })

app.use(cors({ origin: true, credentials: true }))
app.use(express.json({ limit: '1mb' }))
app.use('/uploads', express.static(uploadDirectory))

function hashToken(token) { 
  return crypto.createHash('sha256').update(token).digest('hex') 
}
function issueToken(user) { 
  return jwt.sign({ sub: user.id, role: user.role, email: user.email }, jwtSecret, { expiresIn: '7d' }) 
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
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const { role, name } = request.body || {}
  if (!['student', 'teacher', 'admin'].includes(role)) return response.status(400).json({ error: 'Недопустимая роль' })
  const result = database.prepare('UPDATE users SET role = ?, name = ? WHERE id = ?').run(role, typeof name === 'string' ? name.trim() : '', Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  response.json({ user: database.prepare('SELECT id, email, role, name, avatar_path, status, study_group FROM users WHERE id = ?').get(Number(request.params.userId)) })
})

app.patch('/api/admin/users/:userId/password', auth, async (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const { password } = request.body || {}
  if (typeof password !== 'string' || password.length < 8) return response.status(400).json({ error: 'Пароль должен содержать минимум 8 символов' })
  const hash = await bcrypt.hash(password, 12)
  const result = database.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(hash, Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  database.prepare('DELETE FROM sessions WHERE user_id = ?').run(Number(request.params.userId))
  response.status(204).end()
})

app.post('/api/admin/users/:userId/reset-password', auth, (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const userId = Number(request.params.userId)
  const result = database.prepare('UPDATE users SET must_reset_password = 1 WHERE id = ?').run(userId)
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  database.prepare('DELETE FROM sessions WHERE user_id = ?').run(userId)
  response.status(204).end()
})

app.delete('/api/admin/users/:userId/avatar', auth, (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const result = database.prepare('UPDATE users SET avatar_path = NULL WHERE id = ?').run(Number(request.params.userId))
  if (!result.changes) return response.status(404).json({ error: 'Пользователь не найден' })
  response.status(204).end()
})

app.get('/api/admin/logs', auth, (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  response.json({ logs: database.prepare('SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 100').all() })
})

app.get('/api/admin/backup', auth, (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const backupDirectory = path.join(path.dirname(fileURLToPath(import.meta.url)), 'data', 'backups')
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

app.get('/api/chats', auth, (request, response) => response.json({ chats: database.prepare('SELECT c.* FROM chats c JOIN chat_members cm ON cm.chat_id = c.id WHERE cm.user_id = ? ORDER BY c.created_at DESC').all(request.user.sub) }))

app.get('/api/chats/:chatId/messages', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const member = database.prepare('SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?').get(chatId, request.user.sub)
  if (!member) return response.status(403).json({ error: 'Нет доступа к этому чату' })
  const messages = database.prepare(`
    SELECT m.id, m.chat_id, m.author_id, m.text, m.status, m.edited, m.deleted, m.pinned, m.created_at,
           u.name AS author_name, u.email AS author_email
    FROM messages m
    JOIN users u ON u.id = m.author_id
    WHERE m.chat_id = ?
    ORDER BY m.created_at ASC, m.id ASC
  `).all(chatId)
  const pinnedMessages = database.prepare(`
    SELECT m.id, m.chat_id, m.author_id, m.text, m.status, m.edited, m.deleted, m.pinned, m.created_at,
           u.name AS author_name, u.email AS author_email
    FROM messages m JOIN users u ON u.id = m.author_id
    WHERE m.chat_id = ? AND m.pinned = 1 ORDER BY m.created_at ASC, m.id ASC
  `).all(chatId)
  response.json({ messages, pinnedMessages })
})

app.patch('/api/chats/:chatId', auth, upload.single('avatar'), (request, response) => {
  const chatId = Number(request.params.chatId)
  const chat = database.prepare('SELECT * FROM chats WHERE id = ?').get(chatId)
  if (!chat) return response.status(404).json({ error: 'Чат не найден' })
  if (chat.created_by !== request.user.sub) return response.status(403).json({ error: 'Изменять чат может только владелец' })
  const name = typeof request.body?.name === 'string' ? request.body.name.trim() : chat.name
  if (!name || name.length > 120) return response.status(400).json({ error: 'Название должно содержать от 1 до 120 символов' })
  const avatarPath = request.file ? `/uploads/${request.file.filename}` : chat.avatar_path || null
  database.prepare('UPDATE chats SET name = ?, avatar_path = ? WHERE id = ?').run(name, avatarPath, chatId)
  response.json({ chat: database.prepare('SELECT * FROM chats WHERE id = ?').get(chatId) })
})

app.delete('/api/chats/:chatId/avatar', auth, (request, response) => {
  const chatId = Number(request.params.chatId)
  const chat = database.prepare('SELECT id, created_by FROM chats WHERE id = ?').get(chatId)
  if (!chat) return response.status(404).json({ error: 'Чат не найден' })
  if (chat.created_by !== request.user.sub) return response.status(403).json({ error: 'Изменять чат может только владелец' })
  database.prepare('UPDATE chats SET avatar_path = NULL WHERE id = ?').run(chatId)
  response.status(204).end()
})

app.post('/api/messages/:messageId/pin', auth, (request, response) => {
  const messageId = Number(request.params.messageId)
  const message = database.prepare('SELECT m.*, c.created_by, c.type FROM messages m JOIN chats c ON c.id = m.chat_id WHERE m.id = ?').get(messageId)
  if (!message) return response.status(404).json({ error: 'Сообщение не найдено' })
  const member = database.prepare('SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?').get(message.chat_id, request.user.sub)
  if (!member) return response.status(403).json({ error: 'Нет доступа к этому чату' })
  if (message.type !== 'private' && message.created_by !== request.user.sub) return response.status(403).json({ error: 'Закреплять сообщения может только владелец' })
  database.prepare('UPDATE messages SET pinned = CASE pinned WHEN 1 THEN 0 ELSE 1 END WHERE id = ?').run(messageId)
  response.json({ pinned: Boolean(database.prepare('SELECT pinned FROM messages WHERE id = ?').get(messageId).pinned) })
})

app.delete('/api/messages/:messageId', auth, (request, response) => {
  const messageId = Number(request.params.messageId)
  const message = database.prepare('SELECT id, author_id FROM messages WHERE id = ?').get(messageId)
  if (!message) return response.status(404).json({ error: 'Сообщение не найдено' })
  if (message.author_id !== request.user.sub && request.user.role !== 'admin') return response.status(403).json({ error: 'Удалять можно только свои сообщения' })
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

app.get('/api/admin/chats', auth, (request, response) => {
  if (request.user.email.toLowerCase() !== adminEmail || request.user.role !== 'admin') return response.status(403).json({ error: 'Недостаточно прав' })
  const chats = request.query.userId
    ? database.prepare('SELECT c.* FROM chats c JOIN chat_members cm ON cm.chat_id = c.id WHERE cm.user_id = ? ORDER BY c.created_at DESC').all(Number(request.query.userId))
    : database.prepare('SELECT * FROM chats ORDER BY created_at DESC').all()
  response.json({ chats })
})

app.post('/api/chats', auth, (request, response) => {
  const { type, name = null, discipline = null, studyGroup = null, memberIds = [] } = request.body || {}
  if (!['private', 'group', 'channel'].includes(type)) return response.status(400).json({ error: 'Недопустимый тип чата' })
  if (!Array.isArray(memberIds) || memberIds.length === 0) return response.status(400).json({ error: 'Выберите хотя бы одного участника' })
  if (type === 'channel' && !['teacher', 'admin'].includes(request.user.role)) return response.status(403).json({ error: 'Канал может создать только преподаватель' })
  const chat = database.transaction(() => {
    const result = database.prepare('INSERT INTO chats (type, name, discipline, study_group, created_by) VALUES (?, ?, ?, ?, ?)').run(type, name, discipline, studyGroup, request.user.sub)
    const member = database.prepare('INSERT INTO chat_members (chat_id, user_id, member_role) VALUES (?, ?, ?)')
    member.run(result.lastInsertRowid, request.user.sub, 'owner')
    for (const userId of new Set(memberIds.map(Number).filter((userId) => userId > 0 && userId !== request.user.sub))) member.run(result.lastInsertRowid, userId, 'member')
    return database.prepare('SELECT * FROM chats WHERE id = ?').get(result.lastInsertRowid)
  })()
  response.status(201).json({ chat })
})

app.post('/api/uploads', auth, upload.single('file'), (request, response) => {
  if (!request.file) return response.status(400).json({ error: 'Файл не передан' })
  response.status(201).json({ attachment: { path: `/uploads/${request.file.filename}`, name: request.file.originalname, size: request.file.size, type: request.file.mimetype } })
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
      const payload = { type: 'message', chatId: Number(message.chatId), text: String(message.text || '').trim().slice(0, 10000), authorId: user.sub, createdAt: new Date().toISOString() }
      if (payload.chatId && payload.text) {
        const member = database.prepare('SELECT cm.member_role, c.type, c.created_by FROM chat_members cm JOIN chats c ON c.id = cm.chat_id WHERE cm.chat_id = ? AND cm.user_id = ?').get(payload.chatId, user.sub)
        if (!member) return
        if (member.type === 'channel' && member.created_by !== user.sub) {
          socket.send(JSON.stringify({ type: 'error', error: 'В этот канал может писать только владелец' }))
          return
        }
        const result = database.prepare('INSERT INTO messages (chat_id, author_id, text, status) VALUES (?, ?, ?, ?)').run(payload.chatId, payload.authorId, payload.text, 'sent')
        payload.messageId = result.lastInsertRowid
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

server.listen(port, () => console.log(`ART server listening on port ${port}`))
