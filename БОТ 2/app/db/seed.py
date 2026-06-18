import logging

from sqlalchemy import select

from app.db.models import Service, Setting
from app.db.session import async_session_factory
from app.domain.defaults import DEFAULT_TEXTS

logger = logging.getLogger(__name__)

DEFAULT_SERVICES = [
    "Покос травы",
    "Спил деревьев",
    "Расчистка участка",
    "Уборка территории",
]


async def seed_database() -> None:
    async with async_session_factory() as session:
        result = await session.execute(select(Service).limit(1))
        if not result.scalar_one_or_none():
            for i, name in enumerate(DEFAULT_SERVICES):
                session.add(Service(name=name, sort_order=i))
            logger.info("Seeded default services")

        for key, text in DEFAULT_TEXTS.items():
            result = await session.execute(select(Setting).where(Setting.key == key))
            if not result.scalar_one_or_none():
                session.add(Setting(key=key, value={"text": text}))

        await session.commit()
