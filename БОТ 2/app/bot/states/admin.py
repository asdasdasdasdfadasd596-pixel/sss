from aiogram.fsm.state import State, StatesGroup


class AdminExecutorStates(StatesGroup):
    waiting_user = State()
    waiting_name = State()
    edit_name = State()


class AdminServiceStates(StatesGroup):
    waiting_name = State()
    edit_name = State()


class AdminTextStates(StatesGroup):
    waiting_text = State()


class AdminSearchStates(StatesGroup):
    waiting_query = State()
