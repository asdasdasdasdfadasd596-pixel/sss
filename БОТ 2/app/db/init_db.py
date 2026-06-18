from pathlib import Path

from app.config import settings
from app.db.base import Base
from app.db.session import engine


async def init_database() -> None:
    if settings.local_mode:
        Path("data").mkdir(exist_ok=True)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
