from aiogram.filters import BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import TelegramObject


class IsAdmin(BaseFilter):
    async def __call__(self, event: TelegramObject, is_admin: bool = False) -> bool:
        return is_admin


class NotInFsm(BaseFilter):
    async def __call__(self, event: TelegramObject, state: FSMContext) -> bool:
        current = await state.get_state()
        return current is None
