# -*- coding: utf-8 -*-
"""Слайды 1–5."""
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from deck_lib import *


def s01(prs):
    s = new_slide(prs)
    glow(s, -2.2, 3.4, 6.0, ACCENT, 10)
    glow(s, 8.6, -1.8, 7.0, ACCENT, 12)

    label(s, 0.9, 0.95, 8.0, 0.24, "ВКИ НГУ · ВЫПУСКНАЯ РАБОТА · 2026", 10.5, ACCENT2,
          bold=True, spc=2.6)

    # логотип
    card(s, 0.9, 1.45, 1.02, 1.02, fill=ACCENT, line=None, radius=0.26)
    label(s, 0.9, 1.45, 1.02, 1.02, "A", 42, RGBColor(0xFF, 0xFF, 0xFF), bold=True,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    label(s, 2.1, 1.72, 3.0, 0.5, "ART", 34, TEXT, bold=True, spc=2)
    label(s, 2.14, 2.16, 5.0, 0.3, "внутренний мессенджер", 12, MUTED)

    label(s, 0.9, 2.95, 6.2, 1.5,
          "Учебный мессенджер\nдля коммуникации ВКИ НГУ", 31, TEXT, bold=True, line=1.18)

    label(s, 0.92, 4.42, 6.0, 0.7,
          "Вход по учебной почте, чаты групп и дисциплин,\nсообщения в реальном времени, файлы, роли и админ-панель.",
          12.5, MUTED, line=1.35)

    for i, t in enumerate(["Vue 3 + TypeScript", "Node.js + Express", "SQLite + WebSocket"]):
        chip(s, 0.9 + i * 2.06, 5.32, 1.96, 0.4, t, 9.5, TEXT, PANEL2, STROKE)

    ln = s.shapes.add_connector(1, Inches(0.92), Inches(6.12), Inches(6.0), Inches(6.12))
    ln.line.color.rgb = STROKE
    ln.line.width = Pt(0.9)
    label(s, 0.92, 6.28, 6.0, 0.28, "Тарачёв Артём · группа ТРПО 2307а1", 12, TEXT, bold=True)
    label(s, 0.92, 6.6, 6.0, 0.28, "Руководитель: _______________________________", 11, MUTED)

    shot(s, "Фотка чата .png", 7.32, 2.32, 5.2)
    label(s, 7.32, 5.2, 5.2, 0.3, "Экран чатов: список слева, переписка и WebSocket-доставка справа",
          9.5, DIM, align=PP_ALIGN.CENTER)

    notes(s, """Здравствуйте. Тема работы — учебный мессенджер ART для внутренней коммуникации студентов, преподавателей и администрации ВКИ НГУ.
Это full-stack приложение: клиент Vue 3 + TypeScript (Vite), сервер Node.js + Express, база SQLite, доставка сообщений через WebSocket.
Дальше — зачем он нужен и как устроен.

Возможный вопрос: «Чем это лучше Telegram?» — «Это не замена Telegram. Задачи другие: вход только по учебной почте, чаты дисциплин, данные на сервере колледжа, роли студент/преподаватель/администратор».""")


def s02(prs):
    s = new_slide(prs)
    header(s, "Слайд 2 · контекст", "Проблема и цель", 2)

    card(s, 0.7, 1.78, 5.6, 3.77, fill=PANEL, line=STROKE)
    card(s, 0.7, 1.78, 0.055, 3.77, fill=AMBER, line=None, radius=0.5)
    label(s, 1.02, 2.05, 4.2, 0.3, "СЕЙЧАС", 9.5, AMBER, bold=True, spc=2)
    label(s, 1.02, 2.38, 4.9, 0.5, "Коммуникация размазана", 20, TEXT, bold=True)
    bullets(s, 1.02, 3.02, 4.95, 2.5, [
        "Telegram, WhatsApp, почта и личные договорённости",
        "Данные студентов — вне учебного заведения",
        "Нет единой ролевой модели и прав доступа",
        "Учебные материалы теряются в переписке",
    ], 12, MUTED, gap=18)

    arrow_right(s, 6.5, 3.45, 0.4, 0.55, ACCENT)

    card(s, 7.1, 1.78, 5.53, 3.77, fill=PANEL, line=ACCENT, line_w=1.4)
    card(s, 7.1, 1.78, 0.055, 3.77, fill=ACCENT, line=None, radius=0.5)
    label(s, 7.42, 2.05, 4.2, 0.3, "ЦЕЛЬ", 9.5, ACCENT2, bold=True, spc=2)
    label(s, 7.42, 2.38, 4.9, 0.5, "Единое пространство", 20, TEXT, bold=True)
    bullets(s, 7.42, 3.02, 4.9, 2.5, [
        "Свой защищённый мессенджер ВКИ НГУ",
        "Вход только по почте @mer.ci.nsu.ru",
        "Чаты групп и дисциплин, объявления, файлы",
        "Роли: студент / преподаватель / администратор",
    ], 12, TEXT, gap=18)

    card(s, 0.7, 5.85, 11.93, 0.8, fill=PANEL2, line=STROKE)
    label(s, 1.0, 5.93, 1.7, 0.24, "ЗАДАЧИ", 9.5, ACCENT2, bold=True, spc=2)
    label(s, 1.0, 6.17, 11.3, 0.3,
          "авторизация · чаты и роли · WebSocket · файлы · админ-панель · автотесты · документация",
          11.5, TEXT)

    notes(s, """Сейчас общение студентов и преподавателей распределено между внешними мессенджерами, почтой и другими сервисами. Данные лежат вне колледжа, информацию сложно искать, права доступа трудно разграничить.
Нужен внутренний инструмент, который не заменяет Telegram, а решает задачи колледжа: вход по учебной почте, чаты групп и дисциплин, обмен материалами, объявления и роли.
Цель — создать такой мессенджер. Реализовано: регистрация и вход, чаты, сообщения в реальном времени, вложения, роли, админ-панель, автотесты.

Возможный вопрос: «Почему нельзя просто завести группу в Telegram?» — «Тогда нет контроля доступа по учебной почте, нет своих ролей и данных на сервере колледжа».""")


def s03(prs):
    s = new_slide(prs)
    header(s, "Слайд 3 · пользователи", "Роли и возможности", 3)

    roles = [
        ("Гость", "Регистрация и вход — больше ничего", DIM),
        ("Студент", "Личные и групповые чаты, сообщения, файлы, профиль", CYAN),
        ("Преподаватель", "Всё как у студента + каналы и чаты дисциплин, закрепление", ACCENT2),
        ("Администратор", "Пользователи, роли, пароли, пространства, резервная копия БД", AMBER),
        ("Главный администратор", "Единственный, кто может назначать администраторов", RED),
    ]
    y = 1.78
    for name, desc, col in roles:
        card(s, 0.7, y, 11.93, 0.72, fill=PANEL, line=STROKE)
        card(s, 0.7, y, 0.045, 0.72, fill=col, line=None, radius=0.5)
        label(s, 0.98, y, 2.55, 0.72, name, 13, TEXT, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        label(s, 3.6, y, 8.7, 0.72, desc, 12, MUTED, anchor=MSO_ANCHOR.MIDDLE)
        y += 0.84

    card(s, 0.7, 6.05, 11.93, 0.72, fill=PANEL2, line=ACCENT)
    label(s, 1.0, 6.05, 2.4, 0.72, "ВНУТРИ ЧАТА", 9.5, ACCENT2, bold=True, spc=2,
          anchor=MSO_ANCHOR.MIDDLE)
    label(s, 3.6, 6.05, 8.8, 0.72,
          "владелец · администратор чата · участник — права зависят от контекста",
          12, TEXT, anchor=MSO_ANCHOR.MIDDLE)

    notes(s, """Три основные роли: студент, преподаватель, администратор. Гость — неавторизованный пользователь, может только войти или зарегистрироваться.
Студент общается в личных и групповых чатах, отправляет файлы, правит профиль. Преподаватель дополнительно создаёт каналы и чаты дисциплин, закрепляет материалы. Администратор управляет пользователями, ролями, паролями, пространствами и бэкапом.
Отдельно — главный администратор: только он может назначать других администраторов.
Внутри чата своя иерархия: владелец, админ чата, участник — чтобы права учитывали контекст.

Возможный вопрос: «Зачем роль преподавателя, если есть администратор?» — «Преподавателю нужны каналы дисциплин и закрепление, но не управление пользователями».""")


def s04(prs):
    s = new_slide(prs)
    header(s, "Слайд 4 · как устроено", "Архитектура и стек", 4)

    card(s, 0.7, 1.72, 7.55, 0.92, fill=PANEL2, line=ACCENT, line_w=1.2)
    label(s, 1.0, 1.86, 6.9, 0.28, "БРАУЗЕР · SPA", 9, ACCENT2, bold=True, spc=1.8)
    label(s, 1.0, 2.12, 6.9, 0.4, "Vue 3 + TypeScript + Vite", 15, TEXT, bold=True)
    label(s, 5.0, 2.14, 3.0, 0.3, "вход · чаты · админ-панель", 9.5, MUTED, align=PP_ALIGN.RIGHT)

    arrow_down(s, 2.55, 2.7, 0.26, 0.5, ACCENT)
    arrow_down(s, 5.55, 2.7, 0.26, 0.5, CYAN)
    label(s, 2.95, 2.74, 2.5, 0.24, "REST /api · fetch + JSON", 9.5, ACCENT2)
    label(s, 5.95, 2.74, 2.5, 0.24, "WebSocket /ws", 9.5, CYAN)

    card(s, 0.7, 3.26, 7.55, 0.92, fill=PANEL2, line=STROKE)
    label(s, 1.0, 3.4, 6.9, 0.28, "СЕРВЕР", 9, ACCENT2, bold=True, spc=1.8)
    label(s, 1.0, 3.66, 6.9, 0.4, "Node.js + Express 5", 15, TEXT, bold=True)
    label(s, 4.4, 3.68, 3.6, 0.3, "auth · маршруты · multer · WS", 9.5, MUTED,
          align=PP_ALIGN.RIGHT)

    arrow_down(s, 1.9, 4.22, 0.26, 0.42, ACCENT)
    arrow_down(s, 5.2, 4.22, 0.26, 0.42, CYAN)
    label(s, 2.28, 4.3, 1.4, 0.24, "SQL", 9.5, ACCENT2)
    label(s, 5.55, 4.3, 1.6, 0.24, "файлы", 9.5, CYAN)

    card(s, 0.7, 4.7, 3.55, 1.05, fill=PANEL, line=STROKE)
    label(s, 0.98, 4.86, 3.0, 0.28, "SQLite · better-sqlite3", 12.5, TEXT, bold=True)
    label(s, 0.98, 5.16, 3.05, 0.5, "8 таблиц, WAL,\nвнешние ключи, транзакции", 9.5, MUTED, line=1.25)

    card(s, 4.5, 4.7, 3.75, 1.05, fill=PANEL, line=STROKE)
    label(s, 4.78, 4.86, 3.2, 0.28, "back/uploads", 12.5, TEXT, bold=True, font=FM)
    label(s, 4.78, 5.16, 3.2, 0.5, "UUID-имена, лимит 25 МБ,\nв БД только путь", 9.5, MUTED, line=1.25)

    # правый блок: стек
    card(s, 8.55, 1.72, 4.08, 4.03, fill=PANEL, line=STROKE)
    label(s, 8.82, 1.92, 3.5, 0.26, "СТЕК", 9, ACCENT2, bold=True, spc=1.8)
    stack = [
        ("Клиент", "Vue 3 · TypeScript · Vite · Vue Router · Pinia"),
        ("Сервер", "Node.js · Express 5 · better-sqlite3 · ws"),
        ("Защита", "JWT · bcryptjs · сессии в БД"),
        ("Файлы", "multer · diskStorage"),
        ("Тесты", "pytest · unittest · Selenium · requests"),
    ]
    yy = 2.24
    for t, v in stack:
        label(s, 8.82, yy, 3.5, 0.22, t.upper(), 8.5, DIM, bold=True, spc=1.4)
        label(s, 8.82, yy + 0.22, 3.6, 0.42, v, 10.5, TEXT, line=1.2)
        yy += 0.68

    label(s, 0.7, 6.02, 11.93, 0.3,
          "В dev-режиме Vite проксирует /api, /uploads и /ws на backend — браузер работает с одним origin.",
          10.5, MUTED, italic=True)

    card(s, 0.7, 6.35, 11.93, 0.5, fill=PANEL2, line=STROKE)
    label(s, 1.0, 6.35, 11.3, 0.5,
          "REST — авторизация, история, файлы, админка.   WebSocket — только событие «пришло новое сообщение».",
          11, TEXT, anchor=MSO_ANCHOR.MIDDLE)

    notes(s, """Архитектура клиент-серверная. Клиент — одностраничное приложение на Vue 3 и TypeScript, сборка через Vite. Сервер — Node.js и Express.
REST API отвечает за регистрацию, вход, чаты, историю, файлы и админ-функции. WebSocket — только доставка новых сообщений. Разделил каналы осознанно: REST удобнее для обычных запросов и файлов, WS — для мгновенной доставки.
В dev Vite проксирует /api, /uploads и /ws, поэтому браузер видит один origin. База — SQLite через better-sqlite3, файлы — в back/uploads, в БД только пути и метаданные.

Возможный вопрос: «Почему не отдельный сервер для файлов?» — «Для MVP хватает статики из /uploads; в production — S3 и приватное хранилище».""")


def s05(prs):
    s = new_slide(prs)
    header(s, "Слайд 5 · исходники", "Структура проекта", 5)

    card(s, 0.7, 1.75, 8.35, 4.82, fill=RGBColor(0x07, 0x0D, 0x18), line=STROKE, radius=0.03)
    tree = [
        ("messanger_artem/", "", TEXT),
        ("├── back/", "сервер", ACCENT2),
        ("│   ├── index.js", "Express · auth · WS · uploads", ACCENT2),
        ("│   ├── database.js", "схема SQLite, PRAGMA, миграции", ACCENT2),
        ("│   ├── data/art.sqlite", "рабочая база (создаётся при старте)", ACCENT2),
        ("│   └── uploads/", "файлы и аватары", ACCENT2),
        ("├── messanger/", "клиент", CYAN),
        ("│   ├── src/Views/", "AuthView · HomeView · AdminPanelView", CYAN),
        ("│   ├── src/router/", "guard админ-панели", CYAN),
        ("│   └── vite.config.ts", "proxy /api, /uploads, /ws", CYAN),
        ("├── test/", "автотесты", GREEN),
        ("│   ├── conftest.py", "фикстуры и изоляция", GREEN),
        ("│   ├── test_*.py", "API · WebSocket · Selenium", GREEN),
        ("│   └── art_helpers.py", "Api · Account · WsClient", GREEN),
        ("├── ART_ARCHITECTURE.md", "техническая документация", AMBER),
        ("└── пояснительная записка", "требования, роли, use case", AMBER),
    ]
    tb = s.shapes.add_textbox(Inches(1.0), Inches(1.98), Inches(7.75), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, (left, right, col) in enumerate(tree):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.38
        r = p.add_run(); r.text = left
        r.font.size = Pt(12); r.font.name = FM; r.font.color.rgb = col
        if right:
            r2 = p.add_run()
            pad = max(2, 34 - len(left))
            r2.text = " " * pad + right
            r2.font.size = Pt(9.5); r2.font.name = FM; r2.font.color.rgb = DIM

    zones = [
        ("back", "Сервер: точка входа, схема БД, загрузки", ACCENT2),
        ("messanger", "Клиент: 3 экрана, роутер, конфиг Vite", CYAN),
        ("test", "Автотесты и вспомогательные классы", GREEN),
    ]
    yy = 1.75
    for t, d, col in zones:
        card(s, 9.3, yy, 3.33, 1.35, fill=PANEL, line=STROKE)
        card(s, 9.3, yy, 0.045, 1.35, fill=col, line=None, radius=0.5)
        label(s, 9.58, yy + 0.2, 2.9, 0.28, t, 13, TEXT, bold=True, font=FM)
        label(s, 9.58, yy + 0.58, 2.85, 0.6, d, 10, MUTED, line=1.25)
        yy += 1.5

    label(s, 0.7, 6.66, 11.93, 0.3,
          "Клиент и сервер меняются независимо: index.js один, потому что проект учебный; в production — routes / controllers / services.",
          9.5, DIM, italic=True)

    notes(s, """Проект разделён на три зоны. back — сервер: точка входа index.js, схема базы database.js, рабочая база и папка загрузок. messanger — клиент: три экрана, роутер и конфиг Vite. test — автотесты и вспомогательные классы. Отдельно документация: техническое описание и пояснительная записка.
Такое разделение позволяет менять клиент и сервер независимо. index.js один, потому что проект учебный и небольшой; в будущем разделил бы на routes, controllers, services.

Возможный вопрос: «Почему один большой index.js?» — «Для MVP один entry point проще. В production — routes/controllers/services и репозитории для БД».""")
