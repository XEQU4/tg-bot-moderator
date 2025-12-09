import contextlib
import logging

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.users import get_all_banned_users_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.keybords.admin_ikb import IKB
from app.utils.browsing import get_browsing_list
from app.utils.text import edit_text
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.in_({'users', 'now_users', 'next_users'}))
async def clb_users(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id

    is_callback = isinstance(query_message, CallbackQuery)
    action = query_message.data if is_callback else None

    if is_callback:
        log.info(f"[HANDLER:users] user={user_id} action={action}")
    else:
        log.info(f"[HANDLER:users] user={user_id} text={query_message.text}")

    data = await state.get_data()
    users = []

    await bot.send_chat_action(user_id, 'typing')

    # загружаем список забаненных пользователей из стейта если листается now/next
    if isinstance(query_message, CallbackQuery) and query_message.data in ('now_users', 'next_users'):
        users = data.get('users_list', [])
        log.debug(f"[HANDLER:users] using state users_list, count={len(users)}")

    # если пусто — грузим заново
    if not users:
        user_ids = await get_all_banned_users_from_db()
        log.debug(f"[HANDLER:users] found {len(user_ids)} user_ids={user_ids}")

        log.debug("[HANDLER:users] loading fresh user info from Telegram API")
        for user_id in user_ids:
            try:
                user_data = await bot.get_chat(user_id)
                first_name = user_data.first_name
            except TelegramBadRequest:
                log.warning(f"[HANDLER:users] cannot fetch name for user_id={user_id}")
                first_name = "–"

            users.append({"user_id": user_id, "first_name": first_name})

        await state.update_data(users_list=users)
        log.debug(f"[HANDLER:users] users_list saved to state, count={len(users)}")

    # пагинация
    users = await get_browsing_list(query_message, state, users, 'users')
    text = "Список всех забаненных пользователей"
    markup = await IKB.users_menu(users=users)

    log.debug("[HANDLER:users] sending user list page")

    await edit_text(query_message=query_message, text=text, markup=markup, handler='users')


@router.callback_query(F.data == 'back_to_users_menu')
async def clb_back_to_users_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_users_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[HANDLER:back_to_users_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[HANDLER:back_to_users_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[HANDLER:back_to_users_menu] state cleared")

    await clb_users(query, state)


@router.callback_query(F.data.in_({'users_help'}))
async def clb_users_help(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:users_help] user={query.from_user.id}")

    await del_sticker(query, state)

    text = (
        "Здесь у вас есть список всех, кто ограничен в отправке сообщений во всех группах.\n\n"
        "+ Первый параметр – телеграмм ID пользователя;\n"
        "+ Второй параметр – имя пользователя в телеграмме на момент бана;\n"
        "+ Третий параметр – убрать пользователя среди забаненных. Нажав на значок корзины вы можете снова "
        "разрешить пользователю отправлять сообщения.\n\n"
        "Есть несколько команд для управления без подтверждения, то есть, срабатывают сразу:\n\n"
        "+ /ban [ID] – для ограничения пользователя в группах. Вместо [ID] пишите телеграмм ID пользователя. "
        "Например: /ban 784561378\n"
        "+ /unban [ID] – для удаления ограничения пользователя в группах. Вместо [ID] пишите телеграмм "
        "ID пользователя. Например: /unban 784561378"
    )
    markup = await IKB.back_to_clb_menu('users')

    await edit_text(query_message=query, text=text, markup=markup, handler='users')
