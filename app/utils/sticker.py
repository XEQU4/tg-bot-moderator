import contextlib

from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.dispatcher import bot


async def send_sticker(query_message: Message | CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    sticker = "CAACAgIAAxkBAAEPUw1ovT0tH6K38TPJy6X7WbNboW1vYwACSQIAAladvQoqlwydCFMhDjYE"
    bot_sticker_exist = data.get('bot_sticker_exist', False)
    if not bot_sticker_exist:
        if isinstance(query_message, CallbackQuery):
            msg = await query_message.message.answer_sticker(sticker=sticker)
        else:
            msg = await query_message.answer_sticker(sticker=sticker)
        await state.update_data(bot_sticker_message_id=msg.message_id)
        await state.update_data(bot_sticker_exist=True)


async def del_sticker(query_message: Message | CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    bot_sticker_exist = data.get('bot_sticker_exist', False)
    bot_sticker_message_id = data.get('bot_sticker_message_id', None)
    if bot_sticker_exist:
        if bot_sticker_message_id:
            with contextlib.suppress(TelegramBadRequest):
                await bot.delete_message(chat_id=query_message.from_user.id, message_id=bot_sticker_message_id)
            await state.update_data(bot_sticker_exist=False)
        await state.update_data(bot_sticker_message_id=None)
