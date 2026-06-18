import logging
import re

from aiogram import Bot
from aiogram.enums import MessageEntityType
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.user_repo import UserRepository

logger = logging.getLogger(__name__)

_USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{4,31}$")


def _normalize_username(value: str) -> str:
    return value.strip().lstrip("@").lower()


def _extract_username_from_text(text: str) -> str | None:
    text = text.strip()

    link_match = re.search(r"(?:https?://)?t\.me/([a-zA-Z0-9_]+)", text, re.IGNORECASE)
    if link_match:
        return link_match.group(1).lower()

    if text.startswith("@"):
        username = _normalize_username(text)
        return username if _USERNAME_RE.match(username) else None

    if _USERNAME_RE.match(text):
        return text.lower()

    return None


async def resolve_telegram_user(
    message: Message, bot: Bot, session: AsyncSession
) -> tuple[int, str | None] | None:
    """Resolve Telegram user id from forwarded message, mention, username or numeric id."""
    user_repo = UserRepository(session)

    if message.forward_from:
        user = message.forward_from
        return user.id, user.username

    if message.forward_origin:
        sender = getattr(message.forward_origin, "sender_user", None)
        if sender:
            return sender.id, sender.username

    if message.entities and message.text:
        for entity in message.entities:
            if entity.type == MessageEntityType.TEXT_MENTION and entity.user:
                return entity.user.id, entity.user.username

            if entity.type == MessageEntityType.MENTION:
                mention = message.text[entity.offset : entity.offset + entity.length]
                username = _normalize_username(mention)
                if not username:
                    continue
                db_user = await user_repo.get_by_username(username)
                if db_user:
                    return db_user.telegram_id, db_user.username
                resolved = await _resolve_username_via_api(bot, username)
                if resolved:
                    return resolved

    if not message.text:
        return None

    text = message.text.strip()
    if text.isdigit():
        return int(text), None

    username = _extract_username_from_text(text)
    if not username:
        return None

    db_user = await user_repo.get_by_username(username)
    if db_user:
        return db_user.telegram_id, db_user.username

    return await _resolve_username_via_api(bot, username)


async def _resolve_username_via_api(bot: Bot, username: str) -> tuple[int, str | None] | None:
    username = _normalize_username(username)
    for chat_id in (f"@{username}", username):
        try:
            chat = await bot.get_chat(chat_id)
            if chat.id > 0:
                return chat.id, getattr(chat, "username", None) or username
        except TelegramBadRequest as exc:
            logger.debug("get_chat(%s) failed: %s", chat_id, exc)
            continue
    return None
