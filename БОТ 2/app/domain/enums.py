from enum import StrEnum


class UserRole(StrEnum):
    CLIENT = "client"
    EXECUTOR = "executor"
    ADMIN = "admin"


class TicketStatus(StrEnum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    EXECUTOR_DEPARTED = "executor_departed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        labels = {
            TicketStatus.NEW: "Новая",
            TicketStatus.IN_PROGRESS: "В работе",
            TicketStatus.EXECUTOR_DEPARTED: "Исполнитель выехал",
            TicketStatus.COMPLETED: "Выполнена",
            TicketStatus.CANCELLED: "Отменена",
        }
        return labels[self]


class MessageType(StrEnum):
    TEXT = "text"
    PHOTO = "photo"
    VIDEO = "video"
    DOCUMENT = "document"
    VOICE = "voice"
    STICKER = "sticker"


class LogAction(StrEnum):
    TICKET_CREATED = "ticket_created"
    TICKET_STATUS_CHANGED = "ticket_status_changed"
    TICKET_TAKEN = "ticket_taken"
    TICKET_DELETED = "ticket_deleted"
    SETTINGS_CHANGED = "settings_changed"
    SERVICE_CHANGED = "service_changed"
    EXECUTOR_ADDED = "executor_added"
    EXECUTOR_UPDATED = "executor_updated"
    EXECUTOR_DELETED = "executor_deleted"
    TEXT_CHANGED = "text_changed"
