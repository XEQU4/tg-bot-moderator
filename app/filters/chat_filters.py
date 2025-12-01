from typing import Union
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from app.config import config


class IsOwner(Filter):
    """Checking if a user is an owner."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        return query_or_message.from_user.id == config.OWNER


class IsOwnerOrAdmin(Filter):
    """Checking if a user is an administrator or owner."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        return query_or_message.from_user.id in config.ADMINS or query_or_message.from_user.id == config.OWNER


class IsAdmin(Filter):
    """Checking if a user is an administrator"""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        return query_or_message.from_user.id in config.ADMINS
