from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.filters.chat_filters import IsAdmin
from app.filters.command_filter import Command
from app.keybords.admin_ikb import IKB

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(Command(['start', 'menu']))
async def cmd_start_cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()

    sticker = "CAACAgIAAxkBAAEPUw1ovT0tH6K38TPJy6X7WbNboW1vYwACSQIAAladvQoqlwydCFMhDjYE"
    text = "Доброго времени суток. Рад вас видеть! Ваша роль — <b>Админ</b>."
    markup = await IKB.start_menu(is_owner=False)

    await message.answer_sticker(sticker=sticker)
    await message.answer(text=text, reply_markup=markup)
