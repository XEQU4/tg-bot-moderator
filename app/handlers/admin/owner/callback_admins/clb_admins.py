import contextlib
import logging

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.admins import get_all_admin_ids_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwner
from app.keyboards.admin_ikb import IKB
from app.utils.browsing import get_browsing_list
from app.utils.text import edit_text

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())
log = logging.getLogger(__name__)


@router.callback_query(F.data.in_({'admins', 'now_admins', 'next_admins'}))
async def clb_admins(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id

    is_callback = isinstance(query_message, CallbackQuery)
    action = query_message.data if is_callback else None

    if is_callback:
        log.info(f"[HANDLER:admins] user={user_id} action={action}")
    else:
        log.info(f"[HANDLER:admins] user={user_id} text={query_message.text}")

    data = await state.get_data()
    admins = []

    await bot.send_chat_action(user_id, 'typing')

    # загружаем список админов из стейта если листается now/next
    if isinstance(query_message, CallbackQuery) and query_message.data in ('now_admins', 'next_admins'):
        admins = data.get('admins_list', [])
        log.debug(f"[HANDLER:admins] using state admins_list, count={len(admins)}")

    # если пусто — грузим заново
    if not admins:
        admin_ids = await get_all_admin_ids_from_db()
        log.debug(f"[HANDLER:admins] found {len(admin_ids)} admin_ids={admin_ids}")

        log.debug("[HANDLER:admins] loading fresh admin info from Telegram API")
        for admin_id in admin_ids:
            try:
                admin_data = await bot.get_chat(admin_id)
                first_name = admin_data.first_name
            except TelegramBadRequest:
                log.warning(f"[HANDLER:admins] cannot fetch name for admin_id={admin_id}")
                first_name = "–"

            admins.append({"user_id": admin_id, "first_name": first_name})

        await state.update_data(admins_list=admins)
        log.debug(f"[HANDLER:admins] admins_list saved to state, count={len(admins)}")

    # пагинация
    admins = await get_browsing_list(query_message, state, admins, 'admins')
    text = "Список всех администраторов"
    markup = await IKB.admins_menu(admins=admins)

    log.debug("[HANDLER:admins] sending admin list page")

    await edit_text(query_message=query_message, text=text, markup=markup, handler='admins')


@router.callback_query(F.data == 'back_to_admins_menu')
async def clb_back_to_admins_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_admins_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[HANDLER:back_to_admins_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[HANDLER:back_to_admins_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[HANDLER:back_to_admins_menu] state cleared")

    await clb_admins(query, state)
