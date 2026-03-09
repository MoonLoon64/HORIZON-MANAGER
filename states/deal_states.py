from aiogram.fsm.state import State, StatesGroup

class DealStates(StatesGroup):
    choosing_role = State()
    entering_username = State()
    entering_amount = State()
    entering_description = State()
    confirming = State()