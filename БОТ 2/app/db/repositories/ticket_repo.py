from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Executor, ExecutorNotification, Ticket, TicketPhoto
from app.domain.enums import TicketStatus


class TicketRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_next_number(self) -> int:
        result = await self.session.execute(select(func.max(Ticket.number)))
        max_num = result.scalar_one_or_none()
        return (max_num or 0) + 1

    async def create(self, **kwargs) -> Ticket:
        ticket = Ticket(number=await self.get_next_number(), **kwargs)
        self.session.add(ticket)
        await self.session.flush()
        return ticket

    async def get_by_id(self, ticket_id: int) -> Ticket | None:
        result = await self.session.execute(
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .options(
                selectinload(Ticket.photos),
                selectinload(Ticket.service),
                selectinload(Ticket.client),
                selectinload(Ticket.executor).selectinload(Executor.user),
                selectinload(Ticket.notifications),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_number(self, number: int) -> Ticket | None:
        result = await self.session.execute(
            select(Ticket).where(Ticket.number == number).options(selectinload(Ticket.executor))
        )
        return result.scalar_one_or_none()

    async def add_photo(self, ticket_id: int, file_id: str, sort_order: int) -> TicketPhoto:
        photo = TicketPhoto(ticket_id=ticket_id, file_id=file_id, sort_order=sort_order)
        self.session.add(photo)
        await self.session.flush()
        return photo

    async def try_take(self, ticket_id: int, executor_id: int) -> bool:
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            update(Ticket)
            .where(
                Ticket.id == ticket_id,
                Ticket.executor_id.is_(None),
                Ticket.status == TicketStatus.NEW,
            )
            .values(
                executor_id=executor_id,
                status=TicketStatus.IN_PROGRESS,
                taken_at=now,
            )
            .returning(Ticket.id)
        )
        return result.scalar_one_or_none() is not None

    async def update_status(self, ticket: Ticket, status: TicketStatus) -> Ticket:
        ticket.status = status
        now = datetime.now(timezone.utc)
        if status == TicketStatus.COMPLETED:
            ticket.completed_at = now
        elif status == TicketStatus.CANCELLED:
            ticket.cancelled_at = now
        return ticket

    async def search(
        self,
        status: TicketStatus | None = None,
        query: str | None = None,
        limit: int = 10,
        offset: int = 0,
    ) -> list[Ticket]:
        stmt = (
            select(Ticket)
            .options(
                selectinload(Ticket.service),
                selectinload(Ticket.executor),
                selectinload(Ticket.client),
            )
            .order_by(Ticket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if status:
            stmt = stmt.where(Ticket.status == status)
        if query:
            q = f"%{query}%"
            conditions = [Ticket.phone.ilike(q), Ticket.client_name.ilike(q)]
            if query.isdigit():
                conditions.append(Ticket.number == int(query))
            stmt = stmt.where(or_(*conditions))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_status(self, status: TicketStatus) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Ticket).where(Ticket.status == status)
        )
        return result.scalar_one() or 0

    async def count_since(self, since: datetime) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Ticket).where(Ticket.created_at >= since)
        )
        return result.scalar_one() or 0

    async def get_pending_reminders(self, timeout_minutes: int) -> list[Ticket]:
        threshold = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
        result = await self.session.execute(
            select(Ticket)
            .where(
                Ticket.status == TicketStatus.NEW,
                Ticket.reminder_sent.is_(False),
                Ticket.created_at <= threshold,
            )
            .options(selectinload(Ticket.service), selectinload(Ticket.photos))
        )
        return list(result.scalars().all())

    async def mark_reminder_sent(self, ticket: Ticket) -> None:
        ticket.reminder_sent = True

    async def get_all_active_chat_tickets(self, user_id: int) -> list[Ticket]:
        from app.db.models import Executor

        active_statuses = [TicketStatus.IN_PROGRESS, TicketStatus.EXECUTOR_DEPARTED]
        stmt = (
            select(Ticket)
            .outerjoin(Executor, Ticket.executor_id == Executor.id)
            .where(
                Ticket.status.in_(active_statuses),
                or_(Ticket.client_id == user_id, Executor.user_id == user_id),
            )
            .options(
                selectinload(Ticket.client),
                selectinload(Ticket.executor).selectinload(Executor.user),
                selectinload(Ticket.service),
            )
            .order_by(Ticket.taken_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_active_chat_ticket(self, user_id: int) -> Ticket | None:
        from app.db.models import Executor

        active_statuses = [TicketStatus.IN_PROGRESS, TicketStatus.EXECUTOR_DEPARTED]
        stmt = (
            select(Ticket)
            .outerjoin(Executor, Ticket.executor_id == Executor.id)
            .where(
                Ticket.status.in_(active_statuses),
                or_(Ticket.client_id == user_id, Executor.user_id == user_id),
            )
            .options(
                selectinload(Ticket.client),
                selectinload(Ticket.executor).selectinload(Executor.user),
            )
            .order_by(Ticket.taken_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_notification(
        self, ticket_id: int, executor_id: int, chat_id: int, message_id: int
    ) -> ExecutorNotification:
        notification = ExecutorNotification(
            ticket_id=ticket_id,
            executor_id=executor_id,
            chat_id=chat_id,
            message_id=message_id,
        )
        self.session.add(notification)
        await self.session.flush()
        return notification

    async def get_executor_stats(self) -> list[tuple[str, int]]:
        result = await self.session.execute(
            select(Ticket.executor_id, func.count())
            .where(Ticket.executor_id.isnot(None))
            .group_by(Ticket.executor_id)
        )
        return list(result.all())

    async def avg_response_time(self) -> float | None:
        result = await self.session.execute(
            select(func.avg(func.extract("epoch", Ticket.taken_at - Ticket.created_at))).where(
                Ticket.taken_at.isnot(None)
            )
        )
        return result.scalar_one()

    async def avg_completion_time(self) -> float | None:
        result = await self.session.execute(
            select(func.avg(func.extract("epoch", Ticket.completed_at - Ticket.taken_at))).where(
                Ticket.completed_at.isnot(None), Ticket.taken_at.isnot(None)
            )
        )
        return result.scalar_one()
