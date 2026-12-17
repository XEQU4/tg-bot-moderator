import logging
import contextlib

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import BotCommandScopeChat, CallbackQuery, Message

from app.config import config
from app.db.methods.admins import add_admin_to_db, get_all_admin_ids_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwner
from app.handlers.admin.owner.callback_admins.clb_admins import clb_admins
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import AdminAdd
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwner())
router.callback_query.filter(IsOwner())
log = logging.getLogger(__name__)


@router.callback_query(F.data == 'admin_add')
async def clb_admin_add(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"AdminAdd | owner={query.from_user.id} opened admin_add menu")

    await del_sticker(query, state)
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    text = ("🕵🏻‍♂️ Отправьте Telegram ID нового администратора. Например: \n\n"
            "123456789")
    markup = await IKB.admin_add_menu()

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    await state.set_state(AdminAdd.wait_admin_id)
    await state.update_data(query_message_id_add_admin=msg.message_id)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)
    await state.update_data(cancel_messages=cancel_messages)


@router.message(AdminAdd.wait_admin_id)
async def msg_new_admin_id(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    query_message_id_add_admin: int | None = data.get('query_message_id_add_admin')
    flag1 = False

    if message.text is None or not message.text:
        log.warning(f"AdminAdd | empty input | from={message.from_user.id}")

        await message.delete()
        msg = await message.answer(text="⚠️ Текст не обнаружен!")
        if msg.message_id not in cancel_messages:
            cancel_messages.append(msg.message_id)
        await state.update_data(cancel_messages=cancel_messages)
        return None
    try:
        new_admin_id = int(message.text.strip())
    except ValueError:
        log.warning(f"AdminAdd | non-numeric value | from={message.from_user.id} | value={message.text!r}")

        await message.delete()
        msg = await message.answer(text="⚠️ Нужно числовое значение!")
        if msg.message_id not in cancel_messages:
            cancel_messages.append(msg.message_id)
        await state.update_data(cancel_messages=cancel_messages)
        return None
    if new_admin_id == config.OWNER:
        await message.delete()
        msg = await message.answer(text="⚠️ Это ID владельца бота, у него и так есть все права.")
        if msg.message_id not in cancel_messages:
            cancel_messages.append(msg.message_id)
        await state.update_data(cancel_messages=cancel_messages)
        return None

    try:
        admin = await bot.get_chat(chat_id=new_admin_id)
    except TelegramBadRequest:
        log.warning(f"AdminAdd | user not found in Telegram | input={message.text}")

        flag1 = True
        admin = None

    admin_ids = await get_all_admin_ids_from_db()
    if flag1 or new_admin_id in admin_ids:
        if not flag1 and new_admin_id in admin_ids:
            log.info(f"AdminAdd | user already admin | admin_id={admin.id}")

        await message.delete()
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=message.chat.id, message_id=query_message_id_add_admin)

        for cancel_message in cancel_messages:
            with contextlib.suppress(Exception):
                await bot.delete_message(chat_id=message.chat.id, message_id=cancel_message)

        if flag1:
            text = (f"🕵🏻‍♂️ Имя админа: <code>Не опознано</code>\n"
                    f"🆔 TG Идентификатор: <code>{new_admin_id}</code>\n\n"
                    f"Действие: ❌ <b>Добавление отменено</b>\n"
                    f"Причина: <b>Бот не видит этого пользователя: пусть он сначала напишет боту /start</b>")
        else:
            text = (f"🕵🏻‍♂️ Имя админа: {admin.first_name}\n"
                    f"🆔 TG Идентификатор: <code>{admin.id}</code>\n\n"
                    f"Действие: ❌ <b>Добавление отменено</b>\n"
                    f"Причина: <b>Данный пользователь уже является админом бота</b>")
        await message.answer(text=text)

        await state.clear()
        return await clb_admins(message, state)

    log.info(f"AdminAdd | candidate={admin.id} ({admin.first_name}) pending confirmation")

    await message.delete()
    text = (f"🕵🏻‍♂️ Имя админа: {admin.first_name}\n"
            f"🆔 TG Идентификатор: <code>{admin.id}</code>\n\n"
            "Действие: 🪑 <b>Ожидание добавления...</b>")
    markup = await IKB.admin_add_wait_menu(admin.id)

    msg = await message.answer(text=text, reply_markup=markup)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)
    await state.set_state(AdminAdd.confirm)

    text = (f"🕵🏻‍♂️ Имя админа: {admin.first_name}\n"
            f"🆔 TG Идентификатор: <code>{admin.id}</code>\n\n"
            f"Действие: ❌ <b>Добавление отменено</b>\n"
            f"Причина: <b>По инициативе владельца</b>")
    await state.update_data(
        cancel_text=text,
        cancel_messages=cancel_messages,
        new_admin_first_name=admin.first_name
    )
    return None


@router.callback_query(AdminAdd.confirm, F.data.startswith('admin_add-'))
async def msg_new_admin_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    admin_id = int(query.data.split('-')[1])
    admin_first_name = data['new_admin_first_name']

    log.info(f"AdminAdd | confirmed | admin_id={admin_id} | by_owner={query.from_user.id}")

    for cancel_message in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=cancel_message)

    await add_admin_to_db(admin_id)
    log.info(f"AdminAdd | admin added to DB | admin_id={admin_id}")

    text = (f"🕵🏻‍♂️ Имя админа: {admin_first_name}\n"
            f"🆔 TG Идентификатор: <code>{admin_id}</code>\n\n"
            "Действие: ✅ <b>Добавлен новый админ</b>")
    await query.message.answer(text=text)

    if admin_id not in config.ADMINS:
        config.ADMINS.append(admin_id)
    log.debug(f"AdminAdd | added to config.ADMINS | admin_id={admin_id}")

    with contextlib.suppress(TelegramBadRequest):
        await bot.set_my_commands(config.DEFAULT_BOT_COMMANDS, scope=BotCommandScopeChat(chat_id=admin_id))

    await state.clear()
    log.debug(f"AdminAdd | returning to admins menu | by_owner={query.from_user.id}")
    return await clb_admins(query, state)
