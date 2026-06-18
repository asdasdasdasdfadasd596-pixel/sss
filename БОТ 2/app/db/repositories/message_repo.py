from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TicketMessage


class MessageRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        ticket_id: int,
        sender_id: int,
        message_type: str,
        content: str | None = None,
        file_id: str | None = None,
        telegram_message_id: int | None = None,
    ) -> TicketMessage:
        msg = TicketMessage(
            ticket_id=ticket_id,
            sender_id=sender_id,
            message_type=message_type,
            content=content,
            file_id=file_id,
            telegram_message_id=telegram_message_id,
        )
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def get_by_ticket(self, ticket_id: int, limit: int = 50) -> list[TicketMessage]:
        result = await self.session.execute(
            select(TicketMessage)
            .where(TicketMessage.ticket_id == ticket_id)
            .order_by(TicketMessage.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
