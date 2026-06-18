"""Telegram bot entry point."""
import sys
from pathlib import Path

# Корень проекта (папка "БОТ 2") — нужен для import app.* при любом способе запуска
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers.admin.panel import router as admin_router
from app.bot.handlers.client.create_ticket import router as create_ticket_router
from app.bot.handlers.client.start import router as start_router
from app.bot.handlers.common.chat import router as chat_router
from app.bot.handlers.executor.tickets import router as executor_router
from app.bot.middlewares.db import DbSessionMiddleware
from app.bot.middlewares.user import UserMiddleware
from app.config import settings
from app.db.init_db import init_database
from app.db.seed import seed_database
from app.scheduler.jobs import setup_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_storage():
    if settings.local_mode:
        logger.info("Local mode: using MemoryStorage")
        return MemoryStorage()

    from aiogram.fsm.storage.redis import RedisStorage
    from redis.asyncio import Redis

    redis = Redis.from_url(settings.redis_url)
    return RedisStorage(redis=redis)


async def main() -> None:
    await init_database()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=create_storage())

    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(UserMiddleware())

    dp.include_router(start_router)
    dp.include_router(create_ticket_router)
    dp.include_router(executor_router)
    dp.include_router(admin_router)
    dp.include_router(chat_router)

    await seed_database()
    setup_scheduler(bot)

    mode = "local (SQLite)" if settings.local_mode else "production"
    logger.info("Bot started [%s]", mode)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
