import html
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import chats_list_keyboard
from app.bot.states.chat import ChatStates
from app.domain.enums import MessageType
from app.services import ChatService
from app.utils.menu import get_main_menu

logger = logging.getLogger(__name__)

router = Router(name="chat")

EXIT_CHAT_BTN = "◀️ Выйти из чата"
MY_CHATS_BTN = "💬 Мои чаты"


def _detect_message_type(message: Message) -> tuple[MessageType, str | None, str | None]:
    if message.text:
        return MessageType.TEXT, message.text, None
    if message.photo:
        return MessageType.PHOTO, message.caption, message.photo[-1].file_id
    if message.video:
        return MessageType.VIDEO, message.caption, message.video.file_id
    if message.document:
        return MessageType.DOCUMENT, message.caption, message.document.file_id
    if message.voice:
        return MessageType.VOICE, None, message.voice.file_id
    if message.sticker:
        return MessageType.STICKER, None, message.sticker.file_id
    return MessageType.TEXT, None, None


def _is_client(db_user, ticket) -> bool:
    return db_user.id == ticket.client_id


async def _enter_chat(
    ticket_id: int, state: FSMContext, session, db_user, answer_fn
) -> bool:
    chat_service = ChatService(session)
    ticket = await chat_service.get_ticket_for_user(db_user, ticket_id)
    if not ticket:
        await answer_fn("Чат недоступен. Заявка закрыта или не найдена.")
        return False

    await state.clear()
    await state.set_state(ChatStates.active)
    await state.update_data(chat_ticket_id=ticket_id)

    role = "заказчик" if _is_client(db_user, ticket) else "исполнитель"
    keyboard = await get_main_menu(session, db_user, in_chat=True)
    await answer_fn(
        f"💬 Чат по заявке №{ticket.number} открыт ({role}).\n"
        "Пишите сообщения — они уйдут собеседнику.\n"
        "Нажмите «Выйти из чата», чтобы вернуться в меню.",
        reply_markup=keyboard,
    )
    return True


@router.message(F.text == MY_CHATS_BTN)
async def show_chats_list(message: Message, session, db_user, state: FSMContext) -> None:
    await state.clear()
    chat_service = ChatService(session)
    tickets = await chat_service.get_active_tickets(db_user)
    if not tickets:
        await message.answer("Нет активных чатов.")
        return
    if len(tickets) == 1:
        await _enter_chat(tickets[0].id, state, session, db_user, message.answer)
        return
    await message.answer(
        "Выберите чат:",
        reply_markup=chats_list_keyboard(tickets, db_user.id),
    )


@router.callback_query(F.data.startswith("chat:open:"))
async def open_chat_callback(callback: CallbackQuery, state: FSMContext, session, db_user) -> None:
    ticket_id = int(callback.data.split(":")[2])
    await callback.answer()
    await _enter_chat(ticket_id, state, session, db_user, callback.message.answer)


@router.message(F.text == EXIT_CHAT_BTN)
async def exit_chat(message: Message, state: FSMContext, session, db_user) -> None:
    data = await state.get_data()
    ticket_id = data.get("chat_ticket_id")
    await state.clear()
    keyboard = await get_main_menu(session, db_user)
    if ticket_id:
        chat_service = ChatService(session)
        ticket = await chat_service.get_ticket_for_user(db_user, ticket_id)
        number = ticket.number if ticket else ticket_id
        await message.answer(
            f"Вы вышли из чата заявки №{number}.",
            reply_markup=keyboard,
        )
    else:
        await message.answer("Главное меню:", reply_markup=keyboard)


@router.message(ChatStates.active)
async def relay_chat_message(message: Message, state: FSMContext, session, db_user, bot) -> None:
    if message.text == EXIT_CHAT_BTN:
        return
    if message.text in ("📝 Создать заявку", "⚙️ Админ-панель", MY_CHATS_BTN):
        await message.answer("Сначала выйдите из чата — нажмите «◀️ Выйти из чата».")
        return

    data = await state.get_data()
    ticket_id = data.get("chat_ticket_id")
    if not ticket_id:
        await state.clear()
        keyboard = await get_main_menu(session, db_user)
        await message.answer("Чат не найден. Выберите чат заново.", reply_markup=keyboard)
        return

    chat_service = ChatService(session)
    ticket = await chat_service.get_ticket_for_user(db_user, ticket_id)
    if not ticket:
        await state.clear()
        keyboard = await get_main_menu(session, db_user)
        await message.answer("Заявка закрыта. Чат завершён.", reply_markup=keyboard)
        return

    msg_type, content, file_id = _detect_message_type(message)
    prefix = f"💬 Заявка №{ticket.number}\n"

    if _is_client(db_user, ticket):
        if not ticket.executor or not ticket.executor.user:
            await message.answer("Исполнитель ещё не назначен.")
            return
        recipient_id = ticket.executor.user.telegram_id
        sender_label = "Клиент"
    else:
        recipient_id = ticket.client.telegram_id
        sender_label = ticket.executor.display_name if ticket.executor else "Исполнитель"

    await chat_service.save_message(
        ticket.id, db_user.id, msg_type, content, file_id, message.message_id
    )

    safe_content = html.escape(content) if content else ""

    try:
        if msg_type == MessageType.TEXT:
            await bot.send_message(
                recipient_id,
                f"{prefix}<b>{sender_label}:</b> {safe_content}",
                parse_mode="HTML",
            )
        elif msg_type == MessageType.PHOTO:
            await bot.send_photo(
                recipient_id, file_id, caption=f"{prefix}{sender_label}: {content or ''}"
            )
        elif msg_type == MessageType.VIDEO:
            await bot.send_video(
                recipient_id, file_id, caption=f"{prefix}{sender_label}: {content or ''}"
            )
        elif msg_type == MessageType.DOCUMENT:
            await bot.send_document(
                recipient_id, file_id, caption=f"{prefix}{sender_label}: {content or ''}"
            )
        elif msg_type == MessageType.VOICE:
            await bot.send_voice(recipient_id, file_id, caption=f"{prefix}{sender_label}")
        elif msg_type == MessageType.STICKER:
            await bot.send_message(recipient_id, f"{prefix}{sender_label} отправил стикер")
            await bot.send_sticker(recipient_id, file_id)
    except Exception:
        logger.exception("Failed to relay message for ticket %s", ticket.number)
        await message.answer("Не удалось доставить сообщение.")
