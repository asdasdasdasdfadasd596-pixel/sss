from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove


def main_menu_keyboard(is_admin: bool = False, has_chats: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text="📝 Создать заявку")]]
    if has_chats:
        rows.append([KeyboardButton(text="💬 Мои чаты")])
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ Админ-панель")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def chat_mode_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Выйти из чата")]],
        resize_keyboard=True,
    )


def chats_list_keyboard(tickets: list, user_id: int) -> InlineKeyboardMarkup:
    buttons = []
    for t in tickets:
        if t.client_id == user_id:
            label = f"№{t.number} — вы заказчик"
        else:
            name = t.client_name if hasattr(t, "client_name") else "клиент"
            label = f"№{t.number} — {name}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"chat:open:{t.id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def open_chat_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💬 Открыть чат", callback_data=f"chat:open:{ticket_id}")]
        ]
    )


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def services_keyboard(services: list) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=s.name, callback_data=f"svc:{s.id}")]
        for s in services
    ]
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="ticket:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def photos_done_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="✅ Готово", callback_data="photos:done")]]
    )


def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Поделиться контактом", request_contact=True)],
            [KeyboardButton(text="❌ Отмена")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def skip_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⏭ Пропустить")], [KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data="ticket:confirm"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="ticket:cancel"),
            ]
        ]
    )


def executor_ticket_keyboard(ticket_id: int, show_respond: bool = True) -> InlineKeyboardMarkup:
    rows = []
    if show_respond:
        rows.append([InlineKeyboardButton(text="✅ Откликнуться", callback_data=f"exec:take:{ticket_id}")])
    rows.append([
        InlineKeyboardButton(text="📷 Фото", callback_data=f"exec:photos:{ticket_id}"),
        InlineKeyboardButton(text="❌ Закрыть", callback_data=f"exec:close:{ticket_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def executor_work_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚗 Выехал", callback_data=f"exec:status:{ticket_id}:departed")],
            [InlineKeyboardButton(text="✅ Выполнена", callback_data=f"exec:status:{ticket_id}:completed")],
            [InlineKeyboardButton(text="❌ Отменить", callback_data=f"exec:status:{ticket_id}:cancelled")],
        ]
    )


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📋 Заявки", callback_data="admin:tickets")],
            [InlineKeyboardButton(text="👷 Исполнители", callback_data="admin:executors")],
            [InlineKeyboardButton(text="🔧 Услуги", callback_data="admin:services")],
            [InlineKeyboardButton(text="📝 Тексты", callback_data="admin:texts")],
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats")],
            [InlineKeyboardButton(text="⚙️ Настройки", callback_data="admin:settings")],
        ]
    )


def admin_ticket_filters_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🆕 Новые", callback_data="admin:tlist:new"),
                InlineKeyboardButton(text="🔨 В работе", callback_data="admin:tlist:in_progress"),
            ],
            [
                InlineKeyboardButton(text="✅ Выполненные", callback_data="admin:tlist:completed"),
                InlineKeyboardButton(text="❌ Отмененные", callback_data="admin:tlist:cancelled"),
            ],
            [InlineKeyboardButton(text="🔍 Поиск", callback_data="admin:search")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")],
        ]
    )


def admin_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")]]
    )


def executors_list_keyboard(executors: list) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(
            text=f"{'🟢' if e.is_active else '🔴'} {e.display_name}",
            callback_data=f"admin:exec_view:{e.id}",
        )]
        for e in executors
    ]
    buttons.append([InlineKeyboardButton(text="➕ Добавить исполнителя", callback_data="admin:exec_add")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def executor_actions_keyboard(executor_id: int, is_active: bool) -> InlineKeyboardMarkup:
    toggle_text = "🔴 Отключить" if is_active else "🟢 Включить"
    toggle_data = f"admin:exec_toggle:{executor_id}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Изменить имя", callback_data=f"admin:exec_edit:{executor_id}")],
            [InlineKeyboardButton(text=toggle_text, callback_data=toggle_data)],
            [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"admin:exec_del:{executor_id}")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="admin:executors")],
        ]
    )


def services_admin_keyboard(services: list) -> InlineKeyboardMarkup:
    buttons = []
    for s in services:
        if s.is_active:
            buttons.append([
                InlineKeyboardButton(text=f"✏️ {s.name}", callback_data=f"admin:svc_edit:{s.id}"),
                InlineKeyboardButton(text="⬆️", callback_data=f"admin:svc_up:{s.id}"),
                InlineKeyboardButton(text="⬇️", callback_data=f"admin:svc_down:{s.id}"),
                InlineKeyboardButton(text="🗑", callback_data=f"admin:svc_del:{s.id}"),
            ])
    buttons.append([InlineKeyboardButton(text="➕ Добавить услугу", callback_data="admin:svc_add")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def texts_admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👋 Приветствие", callback_data="admin:text:welcome")],
            [InlineKeyboardButton(text="✅ После заявки", callback_data="admin:text:after_submit")],
            [InlineKeyboardButton(text="📢 Уведомление о статусе", callback_data="admin:text:status_changed")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")],
        ]
    )
