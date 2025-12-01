from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.filters.command_filter import Command

router = Router()


@router.message()
async def delete_messages(message: Message, state: FSMContext) -> None:
    pass
