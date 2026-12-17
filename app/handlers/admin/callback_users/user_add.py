import logging
import contextlib

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.users import ban_user_in_db, get_all_banned_users_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.handlers.admin.callback_users.clb_users import clb_users
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import UserAdd
from app.utils.sticker import del_sticker
from app.utils.user import is_privileged, restrict_user_in_groups

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data == 'user_add')
async def clb_user_add(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"UserAdd | owner/admin={query.from_user.id} opened user_add menu")

    await del_sticker(query, state)
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    text = (
        "👤 Отправьте Telegram ID пользователя для бана. Например:\n\n"
        "123456789"
    )
    markup = await IKB.user_add_menu()

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    await state.set_state(UserAdd.wait_user_id)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)
    await state.update_data(
        query_message_id_add_user=msg.message_id,
        cancel_messages=cancel_messages
    )


@router.message(UserAdd.wait_user_id)
async def msg_new_user_id(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get("cancel_messages", [])
    query_msg_id = data.get("query_message_id_add_user")

    async def fail(text_):
        await message.delete()
        msg__ = await message.answer(text_)
        if msg__.message_id not in cancel_messages:
            cancel_messages.append(msg__.message_id)
        await state.update_data(cancel_messages=cancel_messages)
        return None

    # Validate user id
    if not message.text:
        log.warning(f"UserAdd | empty input | from={message.from_user.id}")
        return await fail("⚠️ Текст не обнаружен!")

    try:
        user_id = int(message.text.strip())
    except ValueError:
        log.warning(f"UserAdd | invalid numeric input | from={message.from_user.id} | value={message.text!r}")
        return await fail("⚠️ Нужно числовое значение!")

    if is_privileged(user_id):
        log.warning(f"UserAdd | attempt to ban owner/admin | user_id={user_id}")
        return await fail("⚠️ Нельзя забанить владельца или админа бота!")

    # Try to fetch user
    try:
        user = await bot.get_chat(user_id)
        user_fetched = True
        user_first_name = user.first_name
    except TelegramBadRequest:
        # User does not exist OR never interacted with Telegram API
        # But this is allowed. We treat this as a "new unknown user"
        log.info(f"UserAdd | user not found in Telegram, but will be added to DB | user_id={user_id}")
        user_fetched = False
        user_first_name = '–'

    await message.delete()
    log.info(f"UserAdd | fetched user | id={user_id} user_first_name={user_first_name}")

    # Check if user already exists in DB
    banned_users = await get_all_banned_users_from_db()
    existed = any(u == user_id for u in banned_users)

    # If new user
    if not existed:
        log.info(f"UserAdd | new user detected | id={user_id}")

        if user_fetched:
            readable = (
                "📌 Бот видит этого пользователя.\n"
                "Ему сразу запретят писать во всех группах, и он попадёт в базу.\n\n"
                f"👤 Имя пользователя: {user_first_name}\n"
                f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
                "Действие: 🪑 <b>Ожидание подтверждения...</b>"
            )
        else:
            readable = (
                "📌 Бот не смог найти этого пользователя в Telegram.\n"
                "Но ID всё равно будет добавлен в базу. Когда бот впервые встретит сообщение "
                "от этого ID в группе — пользователь будет автоматически забанен.\n\n"
                "👤 Имя пользователя: Неизвестно\n"
                f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
                "Действие: 🪑 <b>Ожидание подтверждения...</b>"
            )

        markup = await IKB.user_add_wait_menu(user_id)

        msg_ = await message.answer(readable, reply_markup=markup)

        cancel_messages.append(msg_.message_id)
        await state.update_data(
            cancel_messages=cancel_messages,
            user_id=user_id,
            user_first_name=user_first_name,
            user_fetched=user_fetched
        )

        await state.set_state(UserAdd.confirm)

        return None

    # If user already in DB
    else:
        log.info(f"UserAdd | user already in DB | id={user_id}")

        text = (
            "📌 Пользователь уже в бане.\n\n"
            f"👤 Имя пользователя: {user_first_name}\n"
            f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
            "Действие: ❌ <b>Отмена бана</b>\n"
            "Причина: <b>Пользователь уже находится в бане</b>"
        )

        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=message.chat.id, message_id=query_msg_id)

        for cancel_message in cancel_messages:
            with contextlib.suppress(Exception):
                await bot.delete_message(chat_id=message.chat.id, message_id=cancel_message)

        await message.answer(text=text)

        await state.clear()
        return await clb_users(message, state)


@router.callback_query(UserAdd.confirm, F.data.startswith('user_add-'))
async def msg_new_user_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    user_id = int(query.data.split('-', 1)[1])
    user_first_name = data['user_first_name']
    user_fetched = data['user_fetched']

    log.info(f"UserAdd | confirmed | user_id={user_id} | by_owner/by_admin={query.from_user.id}")

    for cancel_message in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=cancel_message)

    if user_fetched:
        result = await restrict_user_in_groups(user_id=user_id, bot=bot)
        await ban_user_in_db(user_id=user_id)

        log.info(f"UserAdd | User {user_id} restricted and added to DB")
        await query.message.answer(
            text="✅ <b>Пользователь был ограничен в группах и добавлен в базу бота.</b>\n\n" + result
        )
    else:
        await ban_user_in_db(user_id=user_id)
        log.info(f"UserAdd | Bot cannot access {user_id}, added to DB only.")

        await query.message.answer(
            text="⚠️ <b>Бот не смог получить данные пользователя, но он был добавлен в базу для дальнейшего ограничения "
                 "в группах.</b>"
        )

    text = (
        f"👤 Имя пользователя: {user_first_name}\n"
        f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
        f"Действие: ✅ <b>Забанен пользователь</b>"
    )
    await query.message.answer(text=text)

    await state.clear()
    log.debug(f"UserAdd | returning to users menu | by_owner/by_admin={query.from_user.id}")
    return await clb_users(query, state)
