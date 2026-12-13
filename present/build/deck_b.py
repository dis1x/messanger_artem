# -*- coding: utf-8 -*-
"""Слайды 6–9."""
import re
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from deck_lib import *


def js(src):
    """Подсветка строковых литералов в JS-коде."""
    segs = []
    for part in re.split(r"('[^']*')", src):
        if not part:
            continue
        segs.append((part, GREEN if part.startswith("'") else TEXT))
    return segs


def s06(prs):
    s = new_slide(prs)
    header(s, "Слайд 6 · данные", "База данных", 6)

    boxes = [
        ("users", "id · email UNIQUE · password_hash · role · avatar_path", ACCENT),
        ("chat_members", "chat_id · user_id · member_role", CYAN),
        ("chats", "type: private / group / channel · avatar_path", CYAN),
        ("messages", "chat_id · author_id · text · pinned · deleted", ACCENT2),
        ("attachments", "message_id · path · name · size · mime", ACCENT2),
    ]
    ARROW = RGBColor(0x3E, 0x53, 0x82)
    x = 0.79
    for i, (name, cols, col) in enumerate(boxes):
        card(s, x, 2.02, 1.95, 1.12, fill=PANEL, line=col, line_w=1.1)
        label(s, x, 2.16, 1.95, 0.26, name, 12.5, TEXT, bold=True, font=FM,
              align=PP_ALIGN.CENTER)
        label(s, x + 0.1, 2.46, 1.75, 0.6, cols, 7.5, MUTED,
              align=PP_ALIGN.CENTER, line=1.2)
        if i < 4:
            arrow_right(s, x + 2.03, 2.5, 0.32, 0.16, ARROW)
            label(s, x + 1.98, 2.22, 0.42, 0.2, "1:N", 7.5, DIM, align=PP_ALIGN.CENTER)
        x += 2.45

    card(s, 0.79, 3.62, 1.95, 0.78, fill=PANEL, line=ACCENT)
    label(s, 0.79, 3.72, 1.95, 0.24, "sessions", 12, TEXT, bold=True, font=FM,
          align=PP_ALIGN.CENTER)
    label(s, 0.89, 3.98, 1.75, 0.3, "token_hash UNIQUE · expires_at", 7.5, MUTED,
          align=PP_ALIGN.CENTER)
    arrow_down(s, 1.68, 3.16, 0.16, 0.42, ACCENT)

    label(s, 3.0, 3.72, 6.0, 0.3, "users → сообщения: author_id — кто написал (1:N)",
          9, DIM, italic=True)
    label(s, 3.0, 3.98, 6.5, 0.3, "messages → attachments: файлы сообщения (1:N)",
          9, DIM, italic=True)

    card(s, 0.7, 4.62, 11.93, 1.95, fill=PANEL, line=STROKE)
    label(s, 0.98, 4.76, 4.0, 0.26, "КЛЮЧЕВЫЕ ОГРАНИЧЕНИЯ", 9, ACCENT2, bold=True, spc=1.8)
    bullets(s, 0.98, 5.08, 5.4, 1.4, [
        "email — UNIQUE NOT NULL, вход только по учебной почте",
        "role CHECK IN ('student', 'teacher', 'admin')",
        "type CHECK IN ('private', 'group', 'channel')",
        "PRAGMA foreign_keys = ON, journal_mode = WAL",
    ], 10.5, MUTED, gap=6)
    bullets(s, 6.75, 5.08, 5.6, 1.4, [
        "каскадное удаление участников и сообщений",
        "создание чата — в транзакции (чат + владелец + участники)",
        "все запросы параметризованные — через ?",
        "миграции через ALTER TABLE без потери данных",
    ], 10.5, MUTED, gap=6)

    label(s, 0.7, 6.66, 11.93, 0.3,
          "stickers и audit_logs — задел на будущее, в текущем MVP почти не используются.",
          9.5, DIM, italic=True)

    notes(s, """База — SQLite, работаю через better-sqlite3, без ORM. Схема создаётся при старте: CREATE TABLE IF NOT EXISTS. Дополнительные колонки добавляются миграциями через ALTER TABLE, ошибка duplicate column игнорируется — база обновляется без потери данных.
Включены внешние ключи и WAL. Все запросы параметризованные, поэтому ввод не попадает в SQL-строку. Создание чата — в транзакции: чат, владелец, участники; упало — откат.
Таблицы: users, sessions, chats, chat_members, messages, attachments. stickers и audit_logs — задел. Тесты схемы проверяют уникальность почты, роли, типы чатов, FK и каскадное удаление.

Возможный вопрос: «Почему не PostgreSQL?» — «SQLite для MVP: не нужен отдельный сервер, база — один файл, легко запустить. Ограничения — конкурентная запись и один узел; в production перешёл бы на PostgreSQL».""")


def s07(prs):
    s = new_slide(prs)
    header(s, "Слайд 7 · безопасность", "Авторизация и сессии", 7)

    steps = [
        ("Регистрация", "только почта вида name@mer.ci.nsu.ru, пароль от 8 символов"),
        ("Хеш пароля", "bcrypt.hash(password, 12) → users.password_hash"),
        ("JWT", "sub · role · email · jti, срок жизни 7 дней"),
        ("Сессия в БД", "SHA-256(token) + expires_at — токен можно отозвать"),
        ("Клиент", "sessionStorage + заголовок Authorization: Bearer"),
        ("Middleware auth", "подпись → сессия → срок → роль заново из users"),
    ]
    y = 1.75
    for i, (t, d) in enumerate(steps):
        card(s, 0.7, y, 6.25, 0.72, fill=PANEL, line=STROKE)
        num_badge(s, 0.86, y + 0.15, 0.42, i + 1, ACCENT if i < 4 else CYAN, 11)
        label(s, 1.44, y + 0.09, 2.2, 0.26, t, 12, TEXT, bold=True)
        label(s, 1.44, y + 0.34, 5.3, 0.3, d, 9.5, MUTED)
        y += 0.78

    code(s, 7.15, 1.75, 5.48, 2.12, [
        js("const hash = await bcrypt.hash(password, 12)"),
        js(""),
        js("const token = jwt.sign("),
        js("  { sub: user.id, role: user.role },"),
        js("  jwtSecret,"),
        js("  { expiresIn: '7d', jwtid: crypto.randomUUID() }"),
        js(")"),
    ], size=9.5, title="выдача токена")

    code(s, 7.15, 4.02, 5.48, 2.28, [
        js("request.user = jwt.verify(token, jwtSecret)"),
        js(""),
        js("const s = db.prepare('SELECT … FROM sessions"),
        js("              WHERE token_hash = ?').get(h)"),
        js("if (!s || expired(s)) return res.status(401)"),
        js(""),
        js("const u = db.prepare('SELECT role FROM users"),
        js("            WHERE id = ?').get(user.sub)"),
        js("request.user.role = u.role   // роль всегда свежая"),
    ], size=9.5, title="middleware auth")

    card(s, 0.7, 6.4, 11.93, 0.52, fill=PANEL2, line=ACCENT)
    label(s, 0.98, 6.4, 11.4, 0.52,
          "Пароль не хранится в открытом виде. Смена или сброс пароля администратором удаляет все сессии пользователя.",
          10.5, TEXT, anchor=MSO_ANCHOR.MIDDLE)

    notes(s, """Регистрация — только с учебной почтой name@mer.ci.nsu.ru и паролем от 8 символов. Пароль хранится как bcrypt.hash(password, 12). После входа сервер выдаёт JWT на 7 дней: sub, роль, почта и уникальный jti.
Параллельно создаётся запись в sessions — не сам токен, а его SHA-256-хеш и срок жизни. Клиент хранит токен в sessionStorage и отправляет в Authorization: Bearer.
На каждом защищённом запросе auth проверяет подпись, наличие сессии и срок, а потом заново читает роль из users — если администратор сменил роль, она применяется сразу. При выходе сессия удаляется; при смене пароля — все сессии.
Сброс пароля ставит флаг must_reset_password и одноразовый токен на 15 минут.

Возможный вопрос: «Зачем JWT, если есть сессии?» — «JWT даёт подписанные claims и срок, таблица сессий — возможность отзыва. Чистый JWT отозвать нельзя, поэтому схема гибридная».
Возможный вопрос: «Почему токен в sessionStorage?» — «Компромисс: не отправляется автоматически, но уязвим к XSS. В production — HttpOnly + Secure + SameSite cookie и CSRF».""")


def s08(prs):
    s = new_slide(prs)
    header(s, "Слайд 8 · реальное время", "Чаты, сообщения и WebSocket", 8)

    steps = [
        ("Подключение", "/ws?token=…"),
        ("Проверка JWT", "при handshake"),
        ("Членство", "в chat_members"),
        ("Канал?", "пишут owner / admin"),
        ("INSERT", "messages"),
        ("Рассылка", "только участникам"),
    ]
    x = 0.7
    for i, (t, d) in enumerate(steps):
        col = CYAN if i >= 4 else ACCENT
        card(s, x, 1.72, 1.75, 0.8, fill=PANEL, line=col)
        label(s, x + 0.14, 1.82, 1.5, 0.26, t, 11, TEXT, bold=True)
        label(s, x + 0.14, 2.1, 1.5, 0.3, d, 8.5, MUTED, line=1.15)
        if i < 5:
            arrow_right(s, x + 1.78, 2.03, 0.24, 0.18, RGBColor(0x3E, 0x53, 0x82))
        x += 2.036

    shots = [
        ("Новое уведомление в канале.png", "Непрочитанные: счётчик на чате, сброс через /read"),
        ("писать могут толлко администраторы канала.png",
         "Канал: писать могут только владелец и админы"),
        ("прикрепление файлов и взаимодействие с сооб.png",
         "Ответ, редактирование, удаление, закрепление, вложение"),
    ]
    x = 0.7
    for name, cap in shots:
        shot(s, name, x, 3.02, 3.6)
        label(s, x, 4.92, 3.6, 0.46, cap, 9, MUTED, align=PP_ALIGN.CENTER, line=1.25)
        x += 4.17

    card(s, 0.7, 5.62, 11.93, 1.05, fill=PANEL, line=STROKE)
    bullets(s, 0.98, 5.78, 5.6, 0.8, [
        "REST: GET /chats, /chats/:id/messages, PATCH, /read",
        "WebSocket: только событие «пришло новое сообщение»",
    ], 10.5, MUTED, gap=5)
    bullets(s, 6.75, 5.78, 5.7, 0.8, [
        "Это не broadcast: рассылка адресная, по chat_members",
        "Не участник — сообщение не сохраняется и не уходит",
    ], 10.5, MUTED, gap=5)

    notes(s, """Чаты трёх типов: личный, группа, канал. Внутри чата роли: владелец, администратор чата, участник. Владелец создаёт чат, меняет настройки, удаляет. Админ чата закрепляет сообщения и удаляет чужие. В канал пишут только владелец и администраторы.
Непрочитанные считаются по last_read_message_id: открыл чат — вызвался /read, счётчик сбросился. История отдаётся по REST, новые сообщения приходят по WebSocket.
При подключении проверяется JWT, при каждом сообщении — членство в чате. Не участник — сообщение не сохраняется и не рассылается. Канал и нет прав — ошибка. После INSERT сообщение уходит только тем, кто в chat_members: это адресная рассылка, а не глобальный broadcast.
На демо видно в двух вкладках: отправил в одной — появилось в другой без перезагрузки.

Возможный вопрос: «Что при обрыве WebSocket?» — «Показывается ошибка соединения, автоматического reconnect с backoff нет — ограничение MVP. В production — heartbeat, reconnect и очередь недоставленных».""")


def s09(prs):
    s = new_slide(prs)
    header(s, "Слайд 9 · файлы", "Как сохраняются фото и файлы", 9)

    flows = [
        ("Аватар профиля", ACCENT,
         "<input type=file> → FormData('avatar') → POST /api/me/avatar\n"
         "auth → multer → back/uploads/<uuid>.<ext> → users.avatar_path"),
        ("Аватар чата", CYAN,
         "PATCH /api/chats/:id (multipart) → владелец / админ чата / админ\n"
         "chats.avatar_path → broadcast 'chat-updated' всем участникам"),
        ("Файл в сообщении", GREEN,
         "POST /api/uploads → { path, name, size, type } → WebSocket\n"
         "проверка пути и файла → messages + attachments → вложение в чате"),
    ]
    y = 1.75
    for i, (t, col, body) in enumerate(flows):
        card(s, 0.7, y, 7.05, 1.3, fill=PANEL, line=STROKE)
        card(s, 0.7, y, 0.045, 1.3, fill=col, line=None, radius=0.5)
        num_badge(s, 0.92, y + 0.16, 0.36, i + 1, col, 10)
        label(s, 1.42, y + 0.12, 5.9, 0.26, t, 12.5, TEXT, bold=True)
        label(s, 0.94, y + 0.52, 6.6, 0.7, body, 8.5, MUTED, font=FM, line=1.5)
        y += 1.44

    h1 = shot(s, "редактирование пользователя и кнопка админ панели.png", 8.55, 1.75, 1.75,
              crop=(0.012, 0.762, 0.005, 0.185))
    h2 = shot(s, "редактирование чата.png", 10.6, 1.75, 1.5,
              crop=(0.813, 0.015, 0.075, 0.185))
    label(s, 8.55, 1.75 + h1 + 0.14, 1.75, 0.5, "Профиль:\n«Изменить изображение»", 9, MUTED,
          align=PP_ALIGN.CENTER, line=1.25)
    label(s, 10.6, 1.75 + h2 + 0.14, 1.5, 0.5, "Настройки чата:\nиконка и обновление", 9, MUTED,
          align=PP_ALIGN.CENTER, line=1.25)

    card(s, 0.7, 6.35, 11.93, 0.5, fill=PANEL2, line=STROKE)
    label(s, 0.98, 6.35, 11.4, 0.5,
          "UUID вместо имени файла · расширение очищается регуляркой · лимит 25 МБ · в БД только путь",
          10.5, TEXT, anchor=MSO_ANCHOR.MIDDLE)

    notes(s, """Пользователь нажимает «Изменить изображение», выбирает файл. Фронтенд собирает FormData с полем avatar и отправляет POST /api/me/avatar с Bearer-токеном. На сервере сначала auth, потом multer.
Файл сохраняется под UUID плюс безопасное расширение — нет коллизий и path traversal. Ограничение 25 МБ. В базу пишется не бинарник, а путь /uploads/<uuid>.<ext>. Папка /uploads раздаётся статически, фронтенд обновляет sessionStorage и показывает новый аватар.
Аватар чата — так же, но через PATCH /api/chats/:id с multipart; менять может владелец, админ чата или системный администратор. После изменения сервер рассылает chat-updated, и картинка обновляется без перезагрузки.
Файл в сообщении: сначала POST /api/uploads, потом WebSocket с attachment. Сервер проверяет, что путь начинается с /uploads/ и файл существует, затем пишет messages и attachments.

Возможный вопрос: «Почему не BLOB?» — «База остаётся маленькой, файлы раздаются статикой, проще бэкапить; но нужен отдельный бэкап папки».
Ограничения: нет сжатия и ресайза, нет проверки MIME по сигнатуре, старые файлы не удаляются, /uploads публичен, backup не включает папку.""")

