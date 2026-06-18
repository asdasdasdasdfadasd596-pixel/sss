from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.services import SettingsService
from app.utils.menu import get_main_menu

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, session, db_user, state) -> None:
    await state.clear()
    settings = SettingsService(session)
    welcome = await settings.get_text("welcome")
    keyboard = await get_main_menu(session, db_user)
    await message.answer(welcome, reply_markup=keyboard)
