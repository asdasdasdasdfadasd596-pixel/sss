import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.db.session import async_session_factory
from app.db.repositories.user_repo import ExecutorRepository
from app.db.repositories.ticket_repo import TicketRepository
from app.services import TicketService
from app.utils.formatters import format_new_ticket_notify
from app.bot.keyboards import executor_ticket_keyboard

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def send_reminders(bot) -> None:
    async with async_session_factory() as session:
        ticket_service = TicketService(session)
        tickets = await ticket_service.get_pending_reminders()
        if not tickets:
            return

        executor_repo = ExecutorRepository(session)
        executors = await executor_repo.get_active_all()

        for ticket in tickets:
            text = f"⏰ <b>Напоминание! Заявка №{ticket.number}</b>\n\n{format_new_ticket_notify(ticket)}"
            for executor in executors:
                try:
                    await bot.send_message(
                        executor.user.telegram_id,
                        text,
                        parse_mode="HTML",
                        reply_markup=executor_ticket_keyboard(ticket.id),
                    )
                except Exception:
                    pass
            await ticket_service.mark_reminder_sent(ticket)

        await session.commit()
        logger.info("Sent reminders for %d tickets", len(tickets))


def setup_scheduler(bot) -> None:
    scheduler.add_job(
        send_reminders,
        "interval",
        minutes=1,
        args=[bot],
        id="ticket_reminders",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started (reminder timeout: %s min)", settings.reminder_timeout_minutes)
