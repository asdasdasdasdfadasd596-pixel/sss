from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Ticket, User
from app.db.repositories.message_repo import MessageRepository
from app.db.repositories.ticket_repo import TicketRepository
from app.db.repositories.user_repo import ExecutorRepository, LogRepository, ServiceRepository, SettingRepository, UserRepository
from app.domain.defaults import DEFAULT_TEXTS
from app.domain.enums import LogAction, TicketStatus, UserRole
from app.domain.exceptions import TicketAlreadyTakenError, TicketNotFoundError


class SettingsService:
    def __init__(self, session: AsyncSession):
        self.repo = SettingRepository(session)

    async def get_text(self, key: str) -> str:
        return await self.repo.get_value(key, DEFAULT_TEXTS.get(key, ""))

    async def set_text(self, key: str, text: str, user_id: int | None = None) -> None:
        await self.repo.set_value(key, text)
        log_repo = LogRepository(self.session)
        await log_repo.create(LogAction.TEXT_CHANGED, user_id=user_id, entity_type="setting", details={"key": key})

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class UserService:
    def __init__(self, session: AsyncSession):
        self.repo = UserRepository(session)
        self.executor_repo = ExecutorRepository(session)

    async def get_or_create(self, telegram_id: int, username: str | None, full_name: str | None) -> User:
        return await self.repo.get_or_create(telegram_id, username, full_name)

    async def is_admin(self, user: User) -> bool:
        return user.role == UserRole.ADMIN

    async def is_executor(self, user: User) -> bool:
        if user.role == UserRole.EXECUTOR:
            return True
        executor = await self.executor_repo.get_by_user_id(user.id)
        return executor is not None and executor.is_active

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class TicketService:
    def __init__(self, session: AsyncSession):
        self.repo = TicketRepository(session)
        self.service_repo = ServiceRepository(session)
        self.log_repo = LogRepository(session)
        self.settings = SettingsService(session)

    async def create_ticket(
        self,
        client: User,
        service_id: int,
        area_sotki: float,
        address: str,
        phone: str,
        client_name: str,
        photo_file_ids: list[str],
        comment: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> Ticket:
        ticket = await self.repo.create(
            client_id=client.id,
            service_id=service_id,
            area_sotki=area_sotki,
            address=address,
            phone=phone,
            client_name=client_name,
            comment=comment,
            latitude=latitude,
            longitude=longitude,
            status=TicketStatus.NEW,
        )
        for i, file_id in enumerate(photo_file_ids):
            await self.repo.add_photo(ticket.id, file_id, i)
        await self.log_repo.create(
            LogAction.TICKET_CREATED,
            user_id=client.id,
            entity_type="ticket",
            entity_id=ticket.id,
        )
        return await self.repo.get_by_id(ticket.id)  # type: ignore[return-value]

    async def take_ticket(self, ticket_id: int, executor_id: int, user_id: int) -> Ticket:
        ticket = await self.repo.get_by_id(ticket_id)
        if not ticket:
            raise TicketNotFoundError()
        if ticket.executor_id:
            name = ticket.executor.display_name if ticket.executor else "неизвестен"
            raise TicketAlreadyTakenError(name)
        success = await self.repo.try_take(ticket_id, executor_id)
        if not success:
            ticket = await self.repo.get_by_id(ticket_id)
            name = ticket.executor.display_name if ticket and ticket.executor else "неизвестен"
            raise TicketAlreadyTakenError(name)
        await self.log_repo.create(
            LogAction.TICKET_TAKEN,
            user_id=user_id,
            entity_type="ticket",
            entity_id=ticket_id,
            details={"executor_id": executor_id},
        )
        return await self.repo.get_by_id(ticket_id)  # type: ignore[return-value]

    async def change_status(
        self, ticket_id: int, status: TicketStatus, user_id: int | None = None
    ) -> Ticket:
        ticket = await self.repo.get_by_id(ticket_id)
        if not ticket:
            raise TicketNotFoundError()
        old_status = ticket.status
        await self.repo.update_status(ticket, status)
        await self.log_repo.create(
            LogAction.TICKET_STATUS_CHANGED,
            user_id=user_id,
            entity_type="ticket",
            entity_id=ticket_id,
            details={"from": old_status, "to": status},
        )
        return ticket

    async def get_pending_reminders(self) -> list[Ticket]:
        return await self.repo.get_pending_reminders(settings.reminder_timeout_minutes)

    async def mark_reminder_sent(self, ticket: Ticket) -> None:
        await self.repo.mark_reminder_sent(ticket)

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class ExecutorService:
    def __init__(self, session: AsyncSession):
        self.repo = ExecutorRepository(session)
        self.user_repo = UserRepository(session)
        self.log_repo = LogRepository(session)

    async def add_executor(
        self,
        telegram_id: int,
        display_name: str,
        admin_user_id: int,
        username: str | None = None,
    ) -> tuple:
        user = await self.user_repo.get_by_telegram_id(telegram_id)
        if not user:
            user = await self.user_repo.create(telegram_id, username, None, UserRole.EXECUTOR)
        else:
            if username:
                user.username = username
            if user.role != UserRole.ADMIN:
                user.role = UserRole.EXECUTOR
        existing = await self.repo.get_by_user_id(user.id)
        if existing:
            existing.display_name = display_name
            existing.is_active = True
            executor = existing
        else:
            executor = await self.repo.create(user.id, display_name)
        await self.log_repo.create(
            LogAction.EXECUTOR_ADDED,
            user_id=admin_user_id,
            entity_type="executor",
            entity_id=executor.id,
            details={"display_name": display_name, "telegram_id": telegram_id},
        )
        return user, executor

    async def toggle_active(self, executor_id: int, active: bool, admin_user_id: int) -> None:
        executor = await self.repo.get_by_id(executor_id)
        if executor:
            executor.is_active = active
            await self.log_repo.create(
                LogAction.EXECUTOR_UPDATED,
                user_id=admin_user_id,
                entity_type="executor",
                entity_id=executor_id,
                details={"is_active": active},
            )

    async def update_name(self, executor_id: int, name: str, admin_user_id: int) -> None:
        executor = await self.repo.get_by_id(executor_id)
        if executor:
            executor.display_name = name
            await self.log_repo.create(
                LogAction.EXECUTOR_UPDATED,
                user_id=admin_user_id,
                entity_type="executor",
                entity_id=executor_id,
                details={"display_name": name},
            )

    async def delete_executor(self, executor_id: int, admin_user_id: int) -> None:
        executor = await self.repo.get_by_id(executor_id)
        if executor:
            executor.is_active = False
            await self.log_repo.create(
                LogAction.EXECUTOR_DELETED,
                user_id=admin_user_id,
                entity_type="executor",
                entity_id=executor_id,
            )

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class ServiceManagementService:
    def __init__(self, session: AsyncSession):
        self.repo = ServiceRepository(session)
        self.log_repo = LogRepository(session)

    async def add_service(self, name: str, admin_user_id: int) -> None:
        max_order = await self.repo.get_max_sort_order()
        service = await self.repo.create(name, max_order + 1)
        await self.log_repo.create(
            LogAction.SERVICE_CHANGED,
            user_id=admin_user_id,
            entity_type="service",
            entity_id=service.id,
            details={"action": "add", "name": name},
        )

    async def rename_service(self, service_id: int, name: str, admin_user_id: int) -> None:
        service = await self.repo.get_by_id(service_id)
        if service:
            service.name = name
            await self.log_repo.create(
                LogAction.SERVICE_CHANGED,
                user_id=admin_user_id,
                entity_type="service",
                entity_id=service_id,
                details={"action": "rename", "name": name},
            )

    async def delete_service(self, service_id: int, admin_user_id: int) -> None:
        service = await self.repo.get_by_id(service_id)
        if service:
            await self.repo.delete(service)
            await self.log_repo.create(
                LogAction.SERVICE_CHANGED,
                user_id=admin_user_id,
                entity_type="service",
                entity_id=service_id,
                details={"action": "delete"},
            )

    async def move_service(self, service_id: int, direction: str, admin_user_id: int) -> None:
        services = await self.repo.get_all()
        idx = next((i for i, s in enumerate(services) if s.id == service_id), None)
        if idx is None:
            return
        swap_idx = idx - 1 if direction == "up" else idx + 1
        if 0 <= swap_idx < len(services):
            services[idx].sort_order, services[swap_idx].sort_order = (
                services[swap_idx].sort_order,
                services[idx].sort_order,
            )

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class StatsService:
    def __init__(self, session: AsyncSession):
        self.repo = TicketRepository(session)
        self.executor_repo = ExecutorRepository(session)

    async def get_stats(self) -> dict:
        now = datetime.now(timezone.utc)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week = today - timedelta(days=7)
        month = today - timedelta(days=30)

        executors = await self.executor_repo.get_all()
        exec_stats_raw = await self.repo.get_executor_stats()
        exec_map = {e.id: e.display_name for e in executors}
        executor_counts = {exec_map.get(eid, "?"): cnt for eid, cnt in exec_stats_raw}

        avg_response = await self.repo.avg_response_time()
        avg_completion = await self.repo.avg_completion_time()

        return {
            "today": await self.repo.count_since(today),
            "week": await self.repo.count_since(week),
            "month": await self.repo.count_since(month),
            "completed": await self.repo.count_by_status(TicketStatus.COMPLETED),
            "cancelled": await self.repo.count_by_status(TicketStatus.CANCELLED),
            "avg_response_min": round(avg_response / 60, 1) if avg_response else 0,
            "avg_completion_min": round(avg_completion / 60, 1) if avg_completion else 0,
            "executor_counts": executor_counts,
        }

    @property
    def session(self) -> AsyncSession:
        return self.repo.session


class ChatService:
    def __init__(self, session: AsyncSession):
        self.ticket_repo = TicketRepository(session)
        self.message_repo = MessageRepository(session)

    async def get_active_tickets(self, user: User) -> list[Ticket]:
        return await self.ticket_repo.get_all_active_chat_tickets(user.id)

    async def get_active_ticket(self, user: User) -> Ticket | None:
        tickets = await self.get_active_tickets(user)
        return tickets[0] if tickets else None

    async def get_ticket_for_user(self, user: User, ticket_id: int) -> Ticket | None:
        tickets = await self.get_active_tickets(user)
        return next((t for t in tickets if t.id == ticket_id), None)

    async def save_message(
        self,
        ticket_id: int,
        sender_id: int,
        message_type: str,
        content: str | None = None,
        file_id: str | None = None,
        telegram_message_id: int | None = None,
    ) -> None:
        await self.message_repo.create(
            ticket_id, sender_id, message_type, content, file_id, telegram_message_id
        )

    @property
    def session(self) -> AsyncSession:
        return self.ticket_repo.session
