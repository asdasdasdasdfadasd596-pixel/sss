# Telegram-бот для приёма заявок на покос травы и другие услуги.

## Стек

- Python 3.12+
- aiogram 3.x
- PostgreSQL + SQLAlchemy 2.x + Alembic
- Redis (FSM)
- APScheduler
- Docker

## Деплой на Bothost

См. [BOTHOST.md](BOTHOST.md) — команды запуска, переменные окружения, типичные ошибки.

## Быстрый старт

### 1. Настройка

```bash
cp .env.example .env
```

Заполните `.env`:

- `BOT_TOKEN` — токен от [@BotFather](https://t.me/BotFather)
- `ADMIN_IDS` — ваш Telegram User ID (можно несколько через запятую)

### 2. Запуск через Docker

```bash
docker compose up -d --build
docker compose exec bot alembic upgrade head
```

### 3. Локальный запуск (без Docker)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Поднимите PostgreSQL и Redis, укажите хосты в `.env`, затем:

```bash
alembic upgrade head
python -m app.main
```

## Роли

| Роль | Как получить |
|------|----------------|
| Клиент | Любой пользователь после /start |
| Админ | Telegram ID в `ADMIN_IDS` |
| Исполнитель | Добавляется через админ-панель |

## Функционал

- Создание заявки (FSM): услуга → площадь → фото → адрес → телефон → имя → комментарий → подтверждение
- Рассылка заявок активным исполнителям
- Конкурентный отклик с атомарным закреплением
- Relay-чат клиент ↔ исполнитель (текст, фото, видео, документы, голос, стикеры)
- Статусы: Новая → В работе → Исполнитель выехал → Выполнена / Отменена
- Админ-панель: заявки, исполнители, услуги, тексты, статистика
- Повторные уведомления исполнителям (APScheduler)
- Логирование действий в БД

## Структура

```
app/
├── bot/           # handlers, keyboards, states, middlewares
├── db/            # models, repositories, migrations
├── domain/        # enums, exceptions, defaults
├── services/      # business logic
├── scheduler/     # APScheduler jobs
└── utils/         # formatters, notifications
```
