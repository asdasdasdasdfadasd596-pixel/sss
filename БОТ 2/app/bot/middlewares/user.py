from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser

from app.services import UserService


from app.domain.enums import UserRole


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get("event_from_user")
        session = data.get("session")
        if tg_user and session:
            user_service = UserService(session)
            user = await user_service.get_or_create(
                tg_user.id, tg_user.username, tg_user.full_name
            )
            data["db_user"] = user
            data["is_admin"] = user.role == UserRole.ADMIN
        return await handler(event, data)
