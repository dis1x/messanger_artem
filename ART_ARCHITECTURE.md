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

1. подпись JWT; ????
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






## Тестирование

Тесты нужны для автоматической проверки ожидаемого поведения приложения после
изменений. Каждый тест должен проверять одну понятную гарантию и не зависеть от
реальной базы данных, сети или действий пользователя, если это не требуется
самим видом теста.

### Unit-тесты

Unit-тест проверяет небольшой изолированный фрагмент системы: функцию,
валидатор, преобразование данных или ограничение базы. Такой тест запускается
быстро и помогает сразу найти ошибку в конкретном компоненте.

В папке `test/` находятся Python unit-тесты схемы SQLite из
`back/database.js`. Они создают временную базу `:memory:` и проверяют:

- наличие основных таблиц пользователей, сессий, чатов, сообщений и файлов;
- уникальность и обязательность электронной почты пользователя;
- запрет неизвестных ролей и типов чатов через ограничения SQLite;
- работу внешних ключей при добавлении сообщения;
- каскадное удаление участников и сообщений вместе с чатом.

Эти тесты не используют `back/data/art.sqlite`, поэтому не изменяют данные
проекта. Запуск из корня проекта:

```bash
python -m unittest discover -s test -p "test_*.py" -v
```

### Интеграционные тесты

Интеграционные тесты проверяют взаимодействие нескольких частей приложения.
Для ART это может быть связка Express и SQLite: регистрация должна создать
пользователя и сессию, а выход должен удалить сессию. Такие тесты нужны, чтобы
проверить правильность обмена данными между API и базой.

### API-тесты

API-тесты отправляют HTTP-запросы к маршрутам backend и проверяют HTTP-статус,
JSON-ответ и изменения в базе. Для ART полезно проверять регистрацию, вход,
проверку токена, права администратора, создание чата и доступ к сообщениям.
Они находят ошибки валидации и авторизации на границе приложения.

### Тесты WebSocket

WebSocket-тесты проверяют подключение с токеном, отправку сообщения участником
чата и доставку сообщения другим участникам. Отдельно проверяется отказ
пользователю без доступа к чату и запрет отправки в канал пользователем без
прав владельца. Эти проверки нужны из-за того, что WebSocket работает отдельно
от REST API и имеет собственную обработку событий.

### Сквозные и ручные проверки

Сквозной тест проходит пользовательский сценарий целиком: открыть frontend,
зарегистрироваться, создать чат, отправить сообщение, обновить страницу и
выйти из аккаунта. Он показывает, что frontend, backend, база и WebSocket
совместимы.

Ручная проверка нужна для внешнего вида, адаптивности, загрузки файлов,
уведомлений и поведения в браузерах. Такие свойства нельзя полноценно оценить
обычным unit-тестом. Рекомендуемый порядок: сначала unit-тесты компонентов,
затем интеграционные и API-тесты, после этого WebSocket-тесты и полный ручной
сценарий.

















































Для стека Node.js + SQLite + WebSocket и Vue 3 + Vite удобнее всего использовать библиотеку web-push на бэкенде и стандартный Service Worker на фронтенде.

Шаг 1. Бэкенд (back/): VAPID-ключи и хранение подписок

1. Установите пакет в папку back/:bash
npm install web-push
Используйте код с осторожностью.
2. Сгенерируйте VAPID-ключи (один раз через терминал или код) и сохраните их в .env:bash
npx web-push generate-vapid-keys
Используйте код с осторожностью.
3. Добавьте таблицу в SQLite для хранения подписок (у одного пользователя может быть несколько устройств/браузеров):sql
CREATE TABLE IF NOT EXISTS push_subscriptions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  endpoint TEXT UNIQUE NOT NULL,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL
);
Используйте код с осторожностью.
4. Настройте отправку в Node.js при получении нового сообщения:javascript
import webpush from 'web-push';

webpush.setVapidDetails(
  'mailto:admin@your-domain.ru',
  process.env.VAPID_PUBLIC_KEY,
  process.env.VAPID_PRIVATE_KEY
);

async function sendPushNotification(userId, payload) {
  // Достаём все подписки получателя из SQLite
  const subs = db.prepare('SELECT * FROM push_subscriptions WHERE user_id = ?').all(userId);

  for (const sub of subs) {
    const pushConfig = {
      endpoint: sub.endpoint,
      keys: { p256dh: sub.p256dh, auth: sub.auth }
    };

    try {
      await webpush.sendNotification(pushConfig, JSON.stringify(payload));
    } catch (err) {
      // Если подписка протухла (410 Gone или 404), удаляем её из БД
      if (err.statusCode === 410 || err.statusCode === 404) {
        db.prepare('DELETE FROM push_subscriptions WHERE id = ?').run(sub.id);
      }
    }
  }
}
Используйте код с осторожностью.

Шаг 2. Фронтенд (messanger/): Service Worker и подписка

1. Создайте файл messanger/public/sw.js. В Vite файлы из public/ доступны в корне сайта (/sw.js), что обязательно для работы Service Worker:javascript
self.addEventListener('push', (event) => {
  const data = event.data ? event.data.json() : {};

  event.waitUntil(
    self.registration.showNotification(data.title || 'Новое сообщение', {
      body: data.body || '',
      icon: '/icon-192.png',
      tag: `chat-${data.chatId}`, // Группировка уведомлений по чату
      data: { url: `/chat/${data.chatId}` }
    })
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = event.notification.data.url;

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      // Если вкладка уже открыта — фокусируемся на ней
      for (const client of windowClients) {
        if (client.url.includes(targetUrl) && 'focus' in client) {
          return client.focus();
        }
      }
      // Иначе открываем новую вкладку
      if (clients.openWindow) return clients.openWindow(targetUrl);
    })
  );
});
Используйте код с осторожностью.
2. Регистрация и подписка во Vue 3 (вызывать по клику на кнопку «Включить уведомления»):javascript
// utils/push.js
function urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  return Uint8Array.from([...rawData].map((char) => char.charCodeAt(0)));
}

export async function subscribeToPush(vapidPublicKey) {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) return;

  const permission = await Notification.requestPermission();
  if (permission !== 'granted') return;

  const registration = await navigator.serviceWorker.register('/sw.js');
  await navigator.serviceWorker.ready;

  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapidPublicKey)
  });

  // Отправляем объект subscription на ваш Node.js API для записи в SQLite
  await fetch('/api/push/subscribe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(subscription)
  });
}
Используйте код с осторожностью.

Шаг 3. Связка WebSocket + Push (без дублирования)

Чтобы уведомления не дублировались и работали максимально быстро, разделите логику на бэкенде при отправке нового сообщения пользователю:
• Пользователь онлайн по WebSocket: отправляйте сообщение только в сокет. На фронтенде во Vue проверяйте document.hidden: если вкладка свёрнута, показывайте локальное уведомление через new Notification(...) (или через registration.showNotification(...)).
• Пользователь офлайн (нет активного WebSocket-соединения): вызывайте sendPushNotification(receiverId, { title, body, chatId }).
Важно для разработки: Service Worker и Push API работают на http://localhost, но при деплое на сервер им обязательно нужен HTTPS.
Нужна ли помощь с:
• Написанием API-эндпоинта (/api/push/subscribe) на вашем фреймворке (Express, Fastify или чистый http)?
• Настройкой Vite PWA плагина (vite-plugin-pwa), если планируете делать из мессенджера полноценное устанавливаемое приложение?



ctrl+shift-f для форматирования
