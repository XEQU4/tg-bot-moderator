import logging
import contextlib

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.admins import get_all_admin_ids
from app.dispatcher import bot
from app.filters.chat_filters import IsOwner
from app.filters.command_filter import Command
from app.keybords.admin_ikb import IKB
from app.utils.browsing import get_browsing_list
from app.utils.sticker import send_sticker, del_sticker

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())
log = logging.getLogger(__name__)


@router.message(Command(['start', 'menu']))
async def cmd_start_cmd_menu(message: Message, state: FSMContext) -> None:
    log.info(f"[handler start/menu] user={message.from_user.id}")

    await del_sticker(message, state)

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    log.debug(f"[handler start/menu] clearing {len(cancel_messages)} cancel messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=message.chat.id, message_id=msg_id)

    await state.clear()
    await send_sticker(message, state)

    log.debug("[handler start/menu] sending main menu")
    text = "Доброго времени суток. Рад вас видеть! Ваша роль — <b>Владелец</b>."
    markup = await IKB.start_menu(is_owner=True)

    await message.answer(text=text, reply_markup=markup)


@router.callback_query(F.data.in_({'admins', 'now_admins', 'next_admins'}))
async def clb_admins(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id
    log.info(f"[handler admins] user={user_id} action={query_message.data}")

    data = await state.get_data()
    admins = []
    admin_ids = await get_all_admin_ids()

    log.debug(f"[handler admins] found {len(admin_ids)} admin_ids={admin_ids}")

    await bot.send_chat_action(user_id, 'typing')

    # загружаем список админов из стейта если листается now/next
    if isinstance(query_message, CallbackQuery) and query_message.data in ('now_admins', 'next_admins'):
        admins = data.get('admins_list', [])
        log.debug(f"[handler admins] using state admins_list, count={len(admins)}")

    # если пусто — грузим заново
    if not admins:
        log.debug("[handler admins] loading fresh admin info from Telegram API")
        for admin_id in admin_ids:
            try:
                admin_data = await bot.get_chat(admin_id)
                first_name = admin_data.first_name
            except TelegramBadRequest:
                log.warning(f"[handler admins] cannot fetch name for admin_id={admin_id}")
                first_name = "–"

            admins.append({"user_id": admin_id, "first_name": first_name})

        await state.update_data(admins_list=admins)
        log.debug(f"[handler admins] admins_list saved to state, count={len(admins)}")

    # пагинация
    admins = await get_browsing_list(query_message, state, admins, 'admins')
    text = "Список всех администраторов"
    markup = await IKB.admins_menu(admins=admins)

    log.debug("[handler admins] sending admin list page")

    if isinstance(query_message, CallbackQuery):
        try:
            await query_message.message.edit_text(text=text, reply_markup=markup)
        except Exception as e:
            log.warning(f"[handler admins] edit_text failed, fallback to answer. error={e}")
            await query_message.message.answer(text=text, reply_markup=markup)
    else:
        await query_message.answer(text=text, reply_markup=markup)


@router.callback_query(F.data == 'back_to_main_menu')
async def clb_back_to_main_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[handler back_to_main_menu] user={query.from_user.id}")

    await query.message.delete()
    await del_sticker(query, state)
    await cmd_start_cmd_menu(query.message, state)


@router.callback_query(F.data == 'back_to_admins_menu')
async def clb_back_to_admins_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[handler back_to_admins_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[handler back_to_admins_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[handler back_to_admins_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[handler back_to_admins_menu] state cleared")

    await clb_admins(query, state)


@router.callback_query(F.data == 'pass')
async def clb_pass(query: CallbackQuery) -> None:
    log.debug(f"[handler pass] user={query.from_user.id}")
    await query.answer()
