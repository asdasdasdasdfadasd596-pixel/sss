from aiogram import Bot
from aiogram.types import InputMediaPhoto
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import executor_ticket_keyboard
from app.db.models import Ticket
from app.db.repositories.ticket_repo import TicketRepository
from app.db.repositories.user_repo import ExecutorRepository
from app.utils.formatters import format_new_ticket_notify


async def notify_executors_new_ticket(bot: Bot, session: AsyncSession, ticket: Ticket) -> None:
    executor_repo = ExecutorRepository(session)
    ticket_repo = TicketRepository(session)
    executors = await executor_repo.get_active_all()
    text = f"🆕 <b>Новая заявка №{ticket.number}</b>\n\n{format_new_ticket_notify(ticket)}"

    for executor in executors:
        try:
            msg = await bot.send_message(
                executor.user.telegram_id,
                text,
                parse_mode="HTML",
                reply_markup=executor_ticket_keyboard(ticket.id),
            )
            await ticket_repo.add_notification(
                ticket.id, executor.id, executor.user.telegram_id, msg.message_id
            )
        except Exception:
            pass


async def update_executor_messages(
    bot: Bot, session: AsyncSession, ticket: Ticket, taken: bool = False
) -> None:
    ticket_repo = TicketRepository(session)
    ticket = await ticket_repo.get_by_id(ticket.id)
    if not ticket:
        return

    text = f"{'🆕' if not taken else '🔨'} <b>Заявка №{ticket.number}</b>\n\n{format_new_ticket_notify(ticket)}"
    show_respond = ticket.status == "new" and not ticket.executor_id

    for notif in ticket.notifications:
        try:
            await bot.edit_message_text(
                text,
                chat_id=notif.chat_id,
                message_id=notif.message_id,
                parse_mode="HTML",
                reply_markup=executor_ticket_keyboard(ticket.id, show_respond=show_respond),
            )
        except Exception:
            pass
