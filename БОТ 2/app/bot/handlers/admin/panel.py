from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.filters import IsAdmin
from app.bot.keyboards import (
    admin_back_keyboard,
    admin_menu_keyboard,
    admin_ticket_filters_keyboard,
    executors_list_keyboard,
    executor_actions_keyboard,
    services_admin_keyboard,
    texts_admin_keyboard,
)
from app.bot.states.admin import AdminExecutorStates, AdminSearchStates, AdminServiceStates, AdminTextStates
from app.db.repositories.ticket_repo import TicketRepository
from app.db.repositories.user_repo import ExecutorRepository, ServiceRepository
from app.domain.enums import TicketStatus
from app.services import ExecutorService, ServiceManagementService, SettingsService, StatsService
from app.utils.telegram_user import resolve_telegram_user

router = Router(name="admin")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "⚙️ Админ-панель")
async def admin_panel(message: Message) -> None:
    await message.answer("⚙️ <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_menu_keyboard())


@router.callback_query(F.data == "admin:menu")
async def admin_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("⚙️ <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:tickets")
async def admin_tickets(callback: CallbackQuery) -> None:
    await callback.message.edit_text("📋 <b>Заявки</b>", parse_mode="HTML", reply_markup=admin_ticket_filters_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:tlist:"))
async def admin_ticket_list(callback: CallbackQuery, session) -> None:
    status_key = callback.data.split(":")[2]
    status = TicketStatus(status_key) if status_key != "all" else None
    repo = TicketRepository(session)
    tickets = await repo.search(status=status, limit=10)
    if not tickets:
        await callback.answer("Заявок нет", show_alert=True)
        return
    text = f"<b>{TicketStatus(status).label if status else 'Все'}</b> ({len(tickets)}):\n\n"
    for t in tickets:
        text += f"№{t.number} — {t.client_name} — {TicketStatus(t.status).label}\n"
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_ticket_filters_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:search")
async def admin_search_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminSearchStates.waiting_query)
    await callback.message.edit_text(
        "🔍 Введите номер заявки, телефон или имя клиента:"
    )
    await callback.answer()


@router.message(AdminSearchStates.waiting_query)
async def admin_search_query(message: Message, state: FSMContext, session) -> None:
    query = message.text.strip()
    repo = TicketRepository(session)
    tickets = await repo.search(query=query, limit=10)
    await state.clear()
    if not tickets:
        await message.answer("Ничего не найдено.", reply_markup=admin_ticket_filters_keyboard())
        return
    text = "🔍 <b>Результаты поиска:</b>\n\n"
    for t in tickets:
        text += f"№{t.number} — {t.client_name} — {t.phone} — {TicketStatus(t.status).label}\n"
    await message.answer(text, parse_mode="HTML", reply_markup=admin_ticket_filters_keyboard())


@router.callback_query(F.data == "admin:executors")
async def admin_executors(callback: CallbackQuery, session) -> None:
    repo = ExecutorRepository(session)
    executors = await repo.get_all()
    active = sum(1 for e in executors if e.is_active)
    await callback.message.edit_text(
        f"👷 <b>Исполнители</b> ({active} активных / {len(executors)} всего)",
        parse_mode="HTML",
        reply_markup=executors_list_keyboard(executors),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:exec_add")
async def admin_exec_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminExecutorStates.waiting_user)
    await callback.message.edit_text(
        "Добавление исполнителя.\n\n"
        "Отправьте одним из способов:\n"
        "• перешлите любое сообщение от пользователя\n"
        "• Telegram ID (число)\n"
        "• @username (например @ivan)\n\n"
        "Можно добавить неограниченное количество исполнителей."
    )
    await callback.answer()


@router.message(AdminExecutorStates.waiting_user)
async def admin_exec_user(message: Message, state: FSMContext, session, bot) -> None:
    resolved = await resolve_telegram_user(message, bot, session)
    if not resolved:
        await message.answer(
            "Не удалось найти пользователя.\n\n"
            "Попробуйте:\n"
            "• выбрать @username из подсказки Telegram (не вводить вручную)\n"
            "• переслать сообщение от человека\n"
            "• отправить числовой Telegram ID\n"
            "• ссылку t.me/username\n\n"
            "Если @username не находится — пусть человек сначала напишет боту /start."
        )
        return

    telegram_id, username = resolved

    executor_repo = ExecutorRepository(session)
    existing = await executor_repo.get_by_telegram_id(telegram_id)
    if existing and existing.is_active:
        await message.answer(
            f"Этот пользователь уже в списке исполнителей: <b>{existing.display_name}</b>.\n"
            "Добавьте другого человека или измените существующего в списке.",
            parse_mode="HTML",
        )
        return

    await state.update_data(telegram_id=telegram_id, username=username)
    await state.set_state(AdminExecutorStates.waiting_name)
    if existing:
        await message.answer("Исполнитель был отключён ранее. Введите имя для повторной активации:")
    else:
        hint = f" (@{username})" if username else ""
        await message.answer(f"Введите отображаемое имя исполнителя{hint}:")


@router.message(AdminExecutorStates.waiting_name)
async def admin_exec_name(message: Message, state: FSMContext, session, db_user) -> None:
    name = message.text.strip()
    data = await state.get_data()
    service = ExecutorService(session)
    user, executor = await service.add_executor(
        data["telegram_id"],
        name,
        db_user.id,
        username=data.get("username"),
    )
    await state.clear()
    repo = ExecutorRepository(session)
    executors = await repo.get_all()
    count = len(executors)
    await message.answer(
        f"✅ Исполнитель <b>{executor.display_name}</b> добавлен.\n"
        f"Всего исполнителей: {count}",
        parse_mode="HTML",
        reply_markup=executors_list_keyboard(executors),
    )


@router.callback_query(F.data.startswith("admin:exec_view:"))
async def admin_exec_detail(callback: CallbackQuery, session) -> None:
    executor_id = int(callback.data.split(":")[2])
    repo = ExecutorRepository(session)
    executor = await repo.get_by_id(executor_id)
    if not executor:
        await callback.answer("Не найден", show_alert=True)
        return
    status = "активен" if executor.is_active else "отключён"
    await callback.message.edit_text(
        f"👷 <b>{executor.display_name}</b>\nTG ID: {executor.user.telegram_id}\nСтатус: {status}",
        parse_mode="HTML",
        reply_markup=executor_actions_keyboard(executor_id, executor.is_active),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:exec_toggle:"))
async def admin_exec_toggle(callback: CallbackQuery, session, db_user) -> None:
    executor_id = int(callback.data.split(":")[2])
    repo = ExecutorRepository(session)
    executor = await repo.get_by_id(executor_id)
    if executor:
        service = ExecutorService(session)
        await service.toggle_active(executor_id, not executor.is_active, db_user.id)
    await admin_executors(callback, session)


@router.callback_query(F.data.startswith("admin:exec_edit:"))
async def admin_exec_edit(callback: CallbackQuery, state: FSMContext) -> None:
    executor_id = int(callback.data.split(":")[2])
    await state.set_state(AdminExecutorStates.edit_name)
    await state.update_data(executor_id=executor_id)
    await callback.message.edit_text("Введите новое имя исполнителя:")
    await callback.answer()


@router.message(AdminExecutorStates.edit_name)
async def admin_exec_edit_name(message: Message, state: FSMContext, session, db_user) -> None:
    data = await state.get_data()
    service = ExecutorService(session)
    await service.update_name(data["executor_id"], message.text.strip(), db_user.id)
    await state.clear()
    await message.answer("✅ Имя обновлено.")
    repo = ExecutorRepository(session)
    executors = await repo.get_all()
    await message.answer("👷 Исполнители", reply_markup=executors_list_keyboard(executors))


@router.callback_query(F.data.startswith("admin:exec_del:"))
async def admin_exec_del(callback: CallbackQuery, session, db_user) -> None:
    executor_id = int(callback.data.split(":")[2])
    service = ExecutorService(session)
    await service.delete_executor(executor_id, db_user.id)
    await admin_executors(callback, session)


@router.callback_query(F.data == "admin:services")
async def admin_services(callback: CallbackQuery, session) -> None:
    repo = ServiceRepository(session)
    services = await repo.get_all()
    await callback.message.edit_text(
        "🔧 <b>Услуги</b>",
        parse_mode="HTML",
        reply_markup=services_admin_keyboard(services),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:svc_add")
async def admin_svc_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminServiceStates.waiting_name)
    await callback.message.edit_text("Введите название новой услуги:")
    await callback.answer()


@router.message(AdminServiceStates.waiting_name)
async def admin_svc_name(message: Message, state: FSMContext, session, db_user) -> None:
    service = ServiceManagementService(session)
    await service.add_service(message.text.strip(), db_user.id)
    await state.clear()
    await message.answer("✅ Услуга добавлена.")
    repo = ServiceRepository(session)
    services = await repo.get_all()
    await message.answer("🔧 Услуги", reply_markup=services_admin_keyboard(services))


@router.callback_query(F.data.startswith("admin:svc_edit:"))
async def admin_svc_edit(callback: CallbackQuery, state: FSMContext) -> None:
    service_id = int(callback.data.split(":")[2])
    await state.set_state(AdminServiceStates.edit_name)
    await state.update_data(service_id=service_id)
    await callback.message.edit_text("Введите новое название услуги:")
    await callback.answer()


@router.message(AdminServiceStates.edit_name)
async def admin_svc_edit_name(message: Message, state: FSMContext, session, db_user) -> None:
    data = await state.get_data()
    service = ServiceManagementService(session)
    await service.rename_service(data["service_id"], message.text.strip(), db_user.id)
    await state.clear()
    await message.answer("✅ Название обновлено.")
    repo = ServiceRepository(session)
    services = await repo.get_all()
    await message.answer("🔧 Услуги", reply_markup=services_admin_keyboard(services))


@router.callback_query(F.data.startswith("admin:svc_del:"))
async def admin_svc_del(callback: CallbackQuery, session, db_user) -> None:
    service_id = int(callback.data.split(":")[2])
    service = ServiceManagementService(session)
    await service.delete_service(service_id, db_user.id)
    await admin_services(callback, session)


@router.callback_query(F.data.startswith("admin:svc_up:"))
async def admin_svc_up(callback: CallbackQuery, session, db_user) -> None:
    service_id = int(callback.data.split(":")[2])
    service = ServiceManagementService(session)
    await service.move_service(service_id, "up", db_user.id)
    await admin_services(callback, session)


@router.callback_query(F.data.startswith("admin:svc_down:"))
async def admin_svc_down(callback: CallbackQuery, session, db_user) -> None:
    service_id = int(callback.data.split(":")[2])
    service = ServiceManagementService(session)
    await service.move_service(service_id, "down", db_user.id)
    await admin_services(callback, session)


@router.callback_query(F.data == "admin:texts")
async def admin_texts(callback: CallbackQuery) -> None:
    await callback.message.edit_text("📝 <b>Тексты</b>", parse_mode="HTML", reply_markup=texts_admin_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:text:"))
async def admin_text_edit(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":")[2]
    await state.set_state(AdminTextStates.waiting_text)
    await state.update_data(text_key=key)
    await callback.message.edit_text(f"Введите новый текст для «{key}»:")
    await callback.answer()


@router.message(AdminTextStates.waiting_text)
async def admin_text_save(message: Message, state: FSMContext, session, db_user) -> None:
    data = await state.get_data()
    settings = SettingsService(session)
    await settings.set_text(data["text_key"], message.text, db_user.id)
    await state.clear()
    await message.answer("✅ Текст сохранён.", reply_markup=texts_admin_keyboard())


@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery, session) -> None:
    stats_service = StatsService(session)
    stats = await stats_service.get_stats()
    exec_lines = "\n".join(f"  • {name}: {cnt}" for name, cnt in stats["executor_counts"].items()) or "  нет данных"
    text = (
        "📊 <b>Статистика</b>\n\n"
        f"Сегодня: {stats['today']}\n"
        f"За неделю: {stats['week']}\n"
        f"За месяц: {stats['month']}\n"
        f"Выполнено: {stats['completed']}\n"
        f"Отменено: {stats['cancelled']}\n"
        f"Среднее время отклика: {stats['avg_response_min']} мин\n"
        f"Среднее время выполнения: {stats['avg_completion_min']} мин\n\n"
        f"<b>По исполнителям:</b>\n{exec_lines}"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_back_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:settings")
async def admin_settings(callback: CallbackQuery) -> None:
    from app.config import settings

    await callback.message.edit_text(
        f"⚙️ <b>Настройки</b>\n\nТаймаут напоминания: {settings.reminder_timeout_minutes} мин\n"
        "(изменяется через .env)",
        parse_mode="HTML",
        reply_markup=admin_back_keyboard(),
    )
    await callback.answer()
