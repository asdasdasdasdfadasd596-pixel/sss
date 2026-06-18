from app.db.models import Ticket
from app.domain.enums import TicketStatus


def format_ticket_card(ticket: Ticket, for_executor: bool = False) -> str:
    status = TicketStatus(ticket.status)
    lines = [
        f"<b>Заявка №{ticket.number}</b>",
        f"📅 {ticket.created_at.strftime('%d.%m.%Y %H:%M')}",
        f"🔧 Услуга: {ticket.service.name}",
        f"📐 Площадь: {ticket.area_sotki} сот.",
        f"📍 Адрес: {ticket.address}",
        f"📞 Телефон: {ticket.phone}",
        f"👤 Имя: {ticket.client_name}",
    ]
    if ticket.comment:
        lines.append(f"💬 Комментарий: {ticket.comment}")
    if ticket.executor:
        lines.insert(1, f"👷 Исполнитель: {ticket.executor.display_name}")
    lines.append(f"📋 Статус: {status.label}")
    return "\n".join(lines)


def format_ticket_preview(data: dict, service_name: str) -> str:
    lines = [
        "<b>Проверьте данные заявки:</b>\n",
        f"🔧 Услуга: {service_name}",
        f"📐 Площадь: {data['area_sotki']} сот.",
        f"📍 Адрес: {data['address']}",
        f"📞 Телефон: {data['phone']}",
        f"👤 Имя: {data['client_name']}",
        f"📷 Фото: {len(data.get('photos', []))} шт.",
    ]
    if data.get("comment"):
        lines.append(f"💬 Комментарий: {data['comment']}")
    return "\n".join(lines)


def format_new_ticket_notify(ticket: Ticket) -> str:
    return format_ticket_card(ticket, for_executor=True)
