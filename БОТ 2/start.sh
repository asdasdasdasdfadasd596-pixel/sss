#!/bin/bash
set -e

# Переход в папку проекта (где лежит этот скрипт)
cd "$(dirname "$0")"

echo "==> Установка зависимостей..."
pip install --no-cache-dir -r requirements.txt

echo "==> Миграции БД..."
alembic upgrade head

echo "==> Запуск бота..."
exec python run.py
