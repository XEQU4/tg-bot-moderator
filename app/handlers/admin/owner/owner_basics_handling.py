import contextlib
import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.dispatcher import bot
from app.filters.chat_filters import IsOwner
from app.filters.command_filter import Command
from app.keybords.admin_ikb import IKB
from app.utils.sticker import send_sticker, del_sticker

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())
log = logging.getLogger(__name__)


@router.message(Command(['start', 'menu']))
async def cmd_start_cmd_menu(message: Message, state: FSMContext) -> None:
    log.info(f"[HANDLER:start/menu] user={message.from_user.id}")

    await del_sticker(message, state)

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    log.debug(f"[HANDLER:start/menu] clearing {len(cancel_messages)} cancel messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=message.chat.id, message_id=msg_id)

    await state.clear()
    await send_sticker(message, state)

    log.debug("[HANDLER:start/menu] sending main menu")
    text = "Доброго времени суток. Рад вас видеть! Ваша роль — <b>Владелец</b>."
    markup = await IKB.start_menu(is_owner=True)

    await message.answer(text=text, reply_markup=markup)


@router.callback_query(F.data == 'back_to_main_menu')
async def clb_back_to_main_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_main_menu] user={query.from_user.id}")

    await query.message.delete()
    await del_sticker(query, state)
    await cmd_start_cmd_menu(query.message, state)
