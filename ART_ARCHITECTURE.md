# ART — устройство проекта

ART состоит из двух частей:

```text
messanger_artem/
├── back/       # Node.js backend, SQLite и WebSocket
└── messanger/  # Vue 3 + Vite frontend
```

## Запуск

Backend запускается отдельно:

```bash
cd back
node index.js
```

Frontend запускается во втором терминале:

```bash
cd messanger
npm run dev
```

При первом запуске backend создаёт пустую базу:

```text
back/data/art.sqlite
```

В базу не добавляются тестовые пользователи, чаты или сообщения.

## Регистрация и вход

Frontend отправляет JSON на REST API:

```js
const response = await fetch('/api/auth/login', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email, password })
})
```

Backend проверяет учебную почту и пароль:

```js
const emailPattern = /^[^\s@]+@mer\.ci\.nsu\.ru$/i

if (!emailPattern.test(normalizedEmail) || password.length < 8) {
  return response.status(400).json({ error: 'Неверные данные' })
}
```

Пароль сохраняется не в открытом виде:

```js
const hash = await bcrypt.hash(password, 12)
database.prepare(
  'INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?)'
).run(email, hash, 'student')
```

Администратор определяется по адресу:

```text
tarachyovaa@mer.ci.nsu.ru
```

## Сессии

После входа backend создаёт JWT и запись в таблице `sessions`.

В браузере хранится сам токен:

```js
sessionStorage.setItem('art-token', payload.token)
```

В SQLite хранится SHA-256 хеш токена:

```js
database.prepare(
  'INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)'
).run(user.id, hashToken(token), expiresAt)
```

Каждый защищённый API-запрос проверяет:

1. подпись JWT;
2. наличие хеша токена в SQLite;
3. дату окончания сессии.

Срок сессии — 7 дней. При выходе вызывается:

```text
POST /api/auth/logout
```

После этого запись сессии удаляется.

## WebSocket

WebSocket используется только для обмена сообщениями в реальном времени. Он не заменяет REST API.

Frontend подключается так:

```js
const token = sessionStorage.getItem('art-token')
const socket = new WebSocket(
  `ws://${location.host}/ws?token=${encodeURIComponent(token)}`
)
```

Отправка сообщения — обычный JSON:

```js
socket.send(JSON.stringify({
  chatId: selectedChatId,
  text: messageText
}))
```

Backend получает JSON, проверяет пользователя в таблице `chat_members`, записывает сообщение в `messages` и рассылает его подключённым клиентам:

```js
const result = database.prepare(
  'INSERT INTO messages (chat_id, author_id, text, status) VALUES (?, ?, ?, ?)'
).run(chatId, user.sub, text, 'sent')

for (const [peer] of clients) {
  if (peer.readyState === 1) peer.send(JSON.stringify(payload))
}
```

Это простая схема: REST отвечает за аккаунты, чаты, историю и файлы, а WebSocket — за живую доставку сообщений.

## SQLite

Основные таблицы:

- `users` — аккаунты, роли, хеши паролей и профиль;
- `sessions` — активные сессии;
- `chats` — личные чаты, группы и каналы;
- `chat_members` — участники и права в чате;
- `messages` — текст сообщений и их статусы;
- `attachments` — пути к файлам и метаданные;
- `stickers` — стикеры;
- `audit_logs` — технические события.

Все SQL-запросы используют параметры `?`, поэтому пользовательский ввод не подставляется в SQL-строку напрямую.

## Создание чата

Frontend отправляет:

```js
await fetch('/api/chats', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({
    type: 'group',
    name: 'Моя группа',
    memberIds: [2, 3]
  })
})
```

Backend создаёт чат и связывает его с пользователями в `chat_members`. Для группы и канала должен быть выбран хотя бы один участник. Канал доступен преподавателю и администратору.

## Администрирование

Раздел «Права доступа» изменяет выбранную запись `users`:

```text
PATCH /api/admin/users/:userId
```

Там можно сохранить ник и роль. Смена пароля выполняется отдельно:

```text
PATCH /api/admin/users/:userId/password
```

После смены пароля старые сессии пользователя удаляются.

