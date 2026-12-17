import contextlib
import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.messages import get_all_banned_content
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.keyboards.admin_ikb import IKB
from app.utils.browsing import get_browsing_list
from app.utils.text import edit_text
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.in_({'messages', 'now_messages', 'next_messages'}))
async def clb_messages(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id

    is_callback = isinstance(query_message, CallbackQuery)
    action = query_message.data if is_callback else None

    if is_callback:
        log.info(f"[HANDLER:messages] user={user_id} action={action}")
    else:
        log.info(f"[HANDLER:messages] user={user_id} text={query_message.text}")

    data = await state.get_data()
    banned_messages = []

    await bot.send_chat_action(user_id, 'typing')

    # загружаем список сообщений бана из стейта если листается now/next
    if isinstance(query_message, CallbackQuery) and query_message.data in ('now_messages', 'next_messages'):
        banned_messages = data.get('banned_messages_list', [])
        log.debug(f"[HANDLER:messages] using state banned_messages_list, count={len(banned_messages)}")

    # если пусто — грузим заново
    if not banned_messages:
        banned_messages = await get_all_banned_content()
        banned_message_ids = [row['id'] for row in banned_messages]
        log.debug(f"[HANDLER:messages] found {len(banned_messages)} banned_message_ids={banned_message_ids}")

        safe_list = []
        for row in banned_messages:
            safe_list.append({
                "id": row['id'],
                "type": row['type'],
                "match_type": row['match_type'],
                "pattern": row['pattern'],
                "added_by": row['added_by'],
                "created_at": row['created_at'].isoformat() if row['created_at'] else None,
            })

        await state.update_data(banned_messages_list=safe_list)
        log.debug(f"[HANDLER:messages] banned_messages_list saved to state, count={len(banned_messages)}")

    # пагинация
    banned_messages = await get_browsing_list(query_message, state, banned_messages, 'banned_messages')
    text = "Список всех сообщений бана"
    markup = await IKB.messages_menu(banned_messages=banned_messages)

    log.debug("[HANDLER:messages] sending banned messages list page")

    await edit_text(query_message=query_message, text=text, markup=markup, handler='messages')


@router.callback_query(F.data == 'back_to_messages_menu')
async def clb_back_to_messages_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_messages_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[HANDLER:back_to_messages_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[HANDLER:back_to_messages_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[HANDLER:back_to_messages_menu] state cleared")

    await clb_messages(query, state)


@router.callback_query(F.data.in_({'messages_help'}))
async def clb_users_help(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:messages_help] user={query.from_user.id}")

    await del_sticker(query, state)

    text = (
        "Здесь список сообщений бана (фото, видео, голосовые, текст, документы, гифки, стикеры). "
        "Пользователь, отправивший такое сообщение в группу, получает бан.\n\n"
        "+ Первый столбец – ID сообщения бана в базе (нажмите, чтобы посмотреть его);\n"
        "+ Второй столбец – Telegram ID того, кто добавил сообщение бана;\n"
        "+ Третий столбец – дата добавления;\n"
        "+ Четвёртый столбец – удалить сообщение бана.\n\n"
        "При просмотре также показываются:\n"
        "+ Тип сообщения бана – текст / фото / видео / стикер / гифка / голосовое / документ;\n"
        "+ Тип проверки – для текста: полное совпадение / текст как часть сообщения / ссылка внутри "
        "сообщения; для файлов: сравнение по самому файлу.\n\n"
        "Чтобы добавить сообщение бана, просто отправьте или перешлите его боту.\n\n"
        "Команды, которые срабатывают сразу, без подтверждения:\n\n"
        "+ /get_msg [ID] – посмотреть сообщение бана. Например: /get_msg 7\n"
        "+ /del_msg [ID] – удалить сообщение бана. Например: /del_msg 7"
    )
    markup = await IKB.back_to_clb_menu('messages')

    await edit_text(query_message=query, text=text, markup=markup, handler='messages')
