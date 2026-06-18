from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import (
    confirm_keyboard,
    phone_keyboard,
    photos_done_keyboard,
    remove_keyboard,
    services_keyboard,
    skip_keyboard,
)
from app.bot.states.ticket import CreateTicketStates
from app.db.repositories.user_repo import ServiceRepository
from app.services import SettingsService, TicketService
from app.utils.formatters import format_ticket_preview
from app.utils.menu import get_main_menu
from app.utils.notifications import notify_executors_new_ticket

router = Router(name="create_ticket")


@router.message(F.text == "📝 Создать заявку")
async def begin_ticket(message: Message, state: FSMContext, session) -> None:
    await _start_flow(message, state, session)


async def _start_flow(message: Message, state: FSMContext, session) -> None:
    await state.clear()
    repo = ServiceRepository(session)
    services = await repo.get_active_all()
    if not services:
        await message.answer("К сожалению, услуги пока не настроены. Обратитесь к администратору.")
        return
    await state.set_state(CreateTicketStates.service)
    await state.update_data(photos=[])
    await message.answer("Выберите услугу:", reply_markup=services_keyboard(services))


@router.callback_query(CreateTicketStates.service, F.data.startswith("svc:"))
async def select_service(callback: CallbackQuery, state: FSMContext, session) -> None:
    service_id = int(callback.data.split(":")[1])
    repo = ServiceRepository(session)
    service = await repo.get_by_id(service_id)
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return
    await state.update_data(service_id=service_id, service_name=service.name)
    await state.set_state(CreateTicketStates.area)
    await callback.message.edit_text(f"Услуга: <b>{service.name}</b>\n\nВведите площадь участка в сотках:")
    await callback.answer()


@router.message(CreateTicketStates.area)
async def input_area(message: Message, state: FSMContext) -> None:
    text = message.text.replace(",", ".").strip() if message.text else ""
    try:
        area = float(text)
        if area <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Введите корректное число соток, например: 15")
        return
    await state.update_data(area_sotki=area)
    await state.set_state(CreateTicketStates.photos)
    await message.answer(
        "Отправьте от 1 до 10 фотографий участка.\nКогда закончите — нажмите «Готово».",
        reply_markup=photos_done_keyboard(),
    )


@router.message(CreateTicketStates.photos, F.photo)
async def upload_photo(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    photos: list = data.get("photos", [])
    if len(photos) >= 10:
        await message.answer("Максимум 10 фотографий. Нажмите «Готово».")
        return
    photos.append(message.photo[-1].file_id)
    await state.update_data(photos=photos)
    await message.answer(f"Фото {len(photos)}/10 добавлено.")


@router.callback_query(CreateTicketStates.photos, F.data == "photos:done")
async def photos_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    photos = data.get("photos", [])
    if not photos:
        await callback.answer("Отправьте хотя бы 1 фотографию", show_alert=True)
        return
    await state.set_state(CreateTicketStates.address)
    await callback.message.edit_text(
        "Укажите адрес:\n• напишите текстом\n• или отправьте геолокацию 📍"
    )
    await callback.answer()


@router.message(CreateTicketStates.address, F.location)
async def input_location(message: Message, state: FSMContext) -> None:
    loc = message.location
    address = f"📍 {loc.latitude}, {loc.longitude}"
    await state.update_data(address=address, latitude=loc.latitude, longitude=loc.longitude)
    await _ask_phone(message, state)


@router.message(CreateTicketStates.address, F.text)
async def input_address(message: Message, state: FSMContext, session, db_user) -> None:
    if message.text == "❌ Отмена":
        await _cancel(message, state, session, db_user)
        return
    await state.update_data(address=message.text.strip(), latitude=None, longitude=None)
    await _ask_phone(message, state)


async def _ask_phone(message: Message, state: FSMContext) -> None:
    await state.set_state(CreateTicketStates.phone)
    await message.answer(
        "Укажите контактный телефон:",
        reply_markup=phone_keyboard(),
    )


@router.message(CreateTicketStates.phone, F.contact)
async def input_phone_contact(message: Message, state: FSMContext) -> None:
    phone = message.contact.phone_number
    await state.update_data(phone=phone)
    await state.set_state(CreateTicketStates.name)
    await message.answer("Введите ваше имя:", reply_markup=remove_keyboard())


@router.message(CreateTicketStates.phone, F.text)
async def input_phone_text(message: Message, state: FSMContext, session, db_user) -> None:
    if message.text == "❌ Отмена":
        await _cancel(message, state, session, db_user)
        return
    await state.update_data(phone=message.text.strip())
    await state.set_state(CreateTicketStates.name)
    await message.answer("Введите ваше имя:", reply_markup=remove_keyboard())


@router.message(CreateTicketStates.name, F.text)
async def input_name(message: Message, state: FSMContext, session, db_user) -> None:
    if message.text == "❌ Отмена":
        await _cancel(message, state, session, db_user)
        return
    await state.update_data(client_name=message.text.strip())
    await state.set_state(CreateTicketStates.comment)
    await message.answer(
        "Добавьте комментарий (необязательно):",
        reply_markup=skip_keyboard(),
    )


@router.message(CreateTicketStates.comment, F.text)
async def input_comment(message: Message, state: FSMContext, session, db_user) -> None:
    if message.text == "❌ Отмена":
        await _cancel(message, state, session, db_user)
        return
    comment = None if message.text == "⏭ Пропустить" else message.text.strip()
    await state.update_data(comment=comment)
    await _show_confirm(message, state)


async def _show_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(CreateTicketStates.confirm)
    text = format_ticket_preview(data, data["service_name"])
    await message.answer(text, reply_markup=confirm_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "ticket:confirm")
async def confirm_ticket(callback: CallbackQuery, state: FSMContext, session, db_user, bot) -> None:
    data = await state.get_data()
    required = ("service_id", "area_sotki", "address", "phone", "client_name", "photos")
    if not all(k in data for k in required):
        await callback.answer("Данные устарели. Создайте заявку заново.", show_alert=True)
        await state.clear()
        return

    await callback.answer()
    try:
        ticket_service = TicketService(session)
        ticket = await ticket_service.create_ticket(
            client=db_user,
            service_id=data["service_id"],
            area_sotki=data["area_sotki"],
            address=data["address"],
            phone=data["phone"],
            client_name=data["client_name"],
            photo_file_ids=data["photos"],
            comment=data.get("comment"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
        )
        settings = SettingsService(session)
        after_text = await settings.get_text("after_submit")
        await callback.message.edit_text(after_text)
        await state.clear()
        keyboard = await get_main_menu(session, db_user)
        await callback.message.answer("Главное меню:", reply_markup=keyboard)
        await notify_executors_new_ticket(bot, session, ticket)
    except Exception:
        await callback.message.answer("Ошибка при создании заявки. Попробуйте ещё раз.")
        raise


@router.callback_query(F.data == "ticket:cancel")
async def cancel_ticket_callback(callback: CallbackQuery, state: FSMContext, session, db_user) -> None:
    await state.clear()
    keyboard = await get_main_menu(session, db_user)
    await callback.message.edit_text("Создание заявки отменено.")
    await callback.message.answer("Главное меню:", reply_markup=keyboard)
    await callback.answer()


async def _cancel(message: Message, state: FSMContext, session, db_user) -> None:
    await state.clear()
    keyboard = await get_main_menu(session, db_user)
    await message.answer("Создание заявки отменено.", reply_markup=remove_keyboard())
    await message.answer("Главное меню:", reply_markup=keyboard)
