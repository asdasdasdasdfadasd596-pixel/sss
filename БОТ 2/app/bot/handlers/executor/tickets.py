from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, InputMediaPhoto

from app.bot.keyboards import executor_ticket_keyboard, executor_work_keyboard, open_chat_keyboard
from app.db.repositories.user_repo import ExecutorRepository
from app.domain.enums import TicketStatus
from app.domain.exceptions import TicketAlreadyTakenError
from app.services import SettingsService, TicketService
from app.utils.formatters import format_ticket_card
from app.utils.notifications import update_executor_messages

router = Router(name="executor")


@router.callback_query(F.data.startswith("exec:take:"))
async def take_ticket(callback: CallbackQuery, session, db_user, bot: Bot) -> None:
    ticket_id = int(callback.data.split(":")[2])
    executor_repo = ExecutorRepository(session)
    executor = await executor_repo.get_by_user_id(db_user.id)
    if not executor or not executor.is_active:
        await callback.answer("Вы не являетесь активным исполнителем", show_alert=True)
        return

    ticket_service = TicketService(session)
    try:
        ticket = await ticket_service.take_ticket(ticket_id, executor.id, db_user.id)
    except TicketAlreadyTakenError as e:
        await callback.answer(f"Эта заявка уже закреплена за исполнителем {e.executor_name}.", show_alert=True)
        return

    await update_executor_messages(bot, session, ticket, taken=True)

    settings = SettingsService(session)
    notify_text = await settings.get_text("ticket_taken_notify")
    notify_text = notify_text.format(number=ticket.number, executor=executor.display_name)
    try:
        await bot.send_message(
            ticket.client.telegram_id,
            notify_text,
            reply_markup=open_chat_keyboard(ticket.id),
        )
    except Exception:
        pass

    await callback.message.edit_text(
        format_ticket_card(ticket),
        parse_mode="HTML",
        reply_markup=executor_work_keyboard(ticket.id),
    )
    await callback.message.answer(
        f"Заявка №{ticket.number} закреплена за вами.\n"
        "Нажмите «Открыть чат» или «💬 Мои чаты» в меню, чтобы писать клиенту.",
        reply_markup=open_chat_keyboard(ticket.id),
    )
    await callback.answer("Заявка закреплена за вами!")


@router.callback_query(F.data.startswith("exec:photos:"))
async def show_photos(callback: CallbackQuery, session, bot: Bot) -> None:
    ticket_id = int(callback.data.split(":")[2])
    ticket_service = TicketService(session)
    ticket = await ticket_service.repo.get_by_id(ticket_id)
    if not ticket or not ticket.photos:
        await callback.answer("Фото не найдены", show_alert=True)
        return

    media = [InputMediaPhoto(media=p.file_id) for p in ticket.photos[:10]]
    await bot.send_media_group(callback.from_user.id, media)
    await callback.answer()


@router.callback_query(F.data.startswith("exec:close:"))
async def close_card(callback: CallbackQuery) -> None:
    try:
        await callback.message.delete()
    except Exception:
        await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer()


@router.callback_query(F.data.startswith("exec:status:"))
async def change_status(callback: CallbackQuery, session, db_user, bot: Bot) -> None:
    parts = callback.data.split(":")
    ticket_id = int(parts[2])
    status_key = parts[3]

    status_map = {
        "departed": TicketStatus.EXECUTOR_DEPARTED,
        "completed": TicketStatus.COMPLETED,
        "cancelled": TicketStatus.CANCELLED,
    }
    status = status_map.get(status_key)
    if not status:
        return

    ticket_service = TicketService(session)
    ticket = await ticket_service.change_status(ticket_id, status, db_user.id)
    ticket = await ticket_service.repo.get_by_id(ticket.id)

    settings = SettingsService(session)
    status_text = await settings.get_text("status_changed")
    status_text = status_text.format(number=ticket.number, status=TicketStatus(status).label)
    try:
        await bot.send_message(ticket.client.telegram_id, status_text)
    except Exception:
        pass

    await callback.message.edit_text(
        format_ticket_card(ticket),
        parse_mode="HTML",
        reply_markup=None if status in (TicketStatus.COMPLETED, TicketStatus.CANCELLED) else executor_work_keyboard(ticket.id),
    )
    await callback.answer(f"Статус: {TicketStatus(status).label}")
