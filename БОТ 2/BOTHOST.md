# Деплой на Bothost

## Структура на сервере

```
/app/
  БОТ 2/          ← корень проекта
    app/
    alembic/
    requirements.txt
    start.sh
    run.py
    alembic.ini
```

## Команды в панели Bothost

**Корневая папка проекта:** `БОТ 2` (если есть такая настройка)

**Команда сборки (Build):**
```bash
cd "БОТ 2" && pip install -r requirements.txt
```

**Команда запуска (Start):**
```bash
cd "БОТ 2" && bash start.sh
```

Или одной строкой (если нет отдельного Build):
```bash
cd "БОТ 2" && bash start.sh
```

Скрипт `start.sh` сам выполняет:
1. `pip install -r requirements.txt`
2. `alembic upgrade head`
3. `python run.py`

## Переменные окружения

Обязательные:
- `BOT_TOKEN`
- `DATABASE_URL` или `POSTGRES_HOST`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- `REDIS_HOST` (или `REDIS_URL`)

Админы:
- `ADMIN_USERNAMES=guqca,Pyupla`

**Не включайте** `LOCAL_MODE=true` на хостинге.

## Проверка в терминале Bothost

```bash
cd "/app/БОТ 2"
pip install -r requirements.txt
python -c "import sqlalchemy; print('OK', sqlalchemy.__version__)"
bash start.sh
```

## Частые ошибки

| Ошибка | Решение |
|--------|---------|
| `No module named 'app'` | Запускать через `python run.py` или `bash start.sh` из папки `БОТ 2` |
| `No module named 'sqlalchemy'` | Добавить `pip install -r requirements.txt` в Build |
| Контейнер `restarting` | Смотреть логи; обычно нет зависимостей или неверный `BOT_TOKEN` / БД |
