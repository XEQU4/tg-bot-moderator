import logging
import contextlib

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BotCommandScopeChat, CallbackQuery

from app.config import config
from app.db.methods.admins import del_admin_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwner
from app.handlers.admin.owner.callback_admins.clb_admins import clb_admins
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import AdminDel

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())
log = logging.getLogger(__name__)


@router.callback_query(F.data.regexp(r"^admin_del-[a-zA-Z0-9_]+:\d+$"))
async def clb_admin_del(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"AdminDel | start deletion flow | owner={query.from_user.id} | raw_query={query.data}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    query_data = query.data.split('-', 1)[1]
    _, admin_id = query_data.split(':', 1)
    try:
        admin_first_name = (await bot.get_chat(chat_id=admin_id)).first_name
    except Exception:
        admin_first_name = '–'

    log.debug(f"AdminDel | parsed admin candidate | id={admin_id} | name={admin_first_name}")

    text = (
        f"🕵🏻‍♂️ Имя админа: {admin_first_name}\n"
        f"🆔 TG Идентификатор: <code>{admin_id}</code>\n\n"
        "Действие: 🪑 <b>Ожидание увольнения...</b>"
    )
    markup = await IKB.admin_del_wait_menu(admin_id=int(admin_id))

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    log.info(f"AdminDel | waiting confirmation | admin_id={admin_id} | owner={query.from_user.id}")

    await state.set_state(AdminDel.confirm)
    await state.update_data(query_message_id_del_admin=msg.message_id)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)
    await state.update_data(cancel_messages=cancel_messages)

    await state.update_data(admin_first_name=admin_first_name)


@router.callback_query(AdminDel.confirm, F.data.startswith('admin_del-'))
async def clb_admin_del_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    admin_id = int(query.data.split('-', 1)[1])
    admin_first_name = data.get("admin_first_name", "—")

    log.info(f"AdminDel | confirm delete | admin_id={admin_id} | owner={query.from_user.id}")

    for m_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(query.message.chat.id, m_id)

    log.debug(f"AdminDel | cleanup UI messages | count={len(cancel_messages)} | admin_id={admin_id}")

    await del_admin_from_db(admin_id)
    log.info(f"AdminDel | admin removed from DB | admin_id={admin_id}")

    text = (
        f"🕵🏻‍♂️ Имя админа: {admin_first_name}\n"
        f"🆔 TG Идентификатор: <code>{admin_id}</code>\n\n"
        "Действие: ✅ <b>Уволен</b>"
    )

    await query.message.answer(text=text)

    with contextlib.suppress(ValueError):
        config.ADMINS.remove(admin_id)
        log.debug(f"AdminDel | removed from config.ADMINS | admin_id={admin_id}")

    with contextlib.suppress(TelegramBadRequest):
        await bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=admin_id))

    await state.clear()
    log.info(f"AdminDel | returning to admins list | removed_admin={admin_id} | owner={query.from_user.id}")
    return await clb_admins(query, state)
