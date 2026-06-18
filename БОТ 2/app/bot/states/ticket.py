from aiogram.fsm.state import State, StatesGroup


class CreateTicketStates(StatesGroup):
    service = State()
    area = State()
    photos = State()
    address = State()
    phone = State()
    name = State()
    comment = State()
    confirm = State()
