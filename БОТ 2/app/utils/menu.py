from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import chat_mode_keyboard, main_menu_keyboard
from app.db.models import User
from app.domain.enums import UserRole
from app.services import ChatService


async def get_main_menu(session: AsyncSession, user: User, in_chat: bool = False):
    if in_chat:
        return chat_mode_keyboard()
    chats = await ChatService(session).get_active_tickets(user)
    is_admin = user.role == UserRole.ADMIN
    return main_menu_keyboard(is_admin=is_admin, has_chats=bool(chats))
