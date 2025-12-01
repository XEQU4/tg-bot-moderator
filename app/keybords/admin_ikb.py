from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


class IKB:
    """
    Class with inline keyboard functions for admins.
    """

    @staticmethod
    async def start_menu(is_owner: bool) -> InlineKeyboardMarkup:
        keyboard = [
            [
                InlineKeyboardButton(text='📇 Пользователи', callback_data='users'),
            ],
            [
                InlineKeyboardButton(text='📝 Сообщения', callback_data='messages'),
            ],
            [
                InlineKeyboardButton(text='🔖 Регулярки', callback_data='regexes'),
            ],
            [
                InlineKeyboardButton(text='🗃 Группы', callback_data='groups'),
            ],
        ]

        if is_owner:
            keyboard.append(
                [
                    InlineKeyboardButton(text='🪪 Админы', callback_data='admins'),
                ]
            )

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admins_menu(admins: list[dict]) -> InlineKeyboardMarkup:
        keyboard = [
            [
                InlineKeyboardButton(text=f'{admin['user_id']}', callback_data='pass'),
                InlineKeyboardButton(text=f'{admin['first_name']}', callback_data='pass'),
                InlineKeyboardButton(text='🗑', callback_data=f'admin_del-{admin['user_id']}:{admin['first_name']}')
            ]
            for admin in admins
        ]

        keyboard.insert(0, [
            InlineKeyboardButton(text=f'🆔 ID', callback_data='pass'),
            InlineKeyboardButton(text=f'🕵🏻‍♂️ Имя', callback_data='pass'),
            InlineKeyboardButton(text='🗑 Уволить', callback_data='pass')
        ])

        keyboard.append(
            [
                InlineKeyboardButton(text='◀️', callback_data='now_admins'),
                InlineKeyboardButton(text='➕', callback_data='admin_add'),
                InlineKeyboardButton(text='▶️', callback_data='next_admins'),
            ]
        )
        keyboard.append(
            [
                InlineKeyboardButton(text='🏠 В меню', callback_data='back_to_main_menu'),
            ]
        )

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_add_menu() -> InlineKeyboardMarkup:
        keyboard = [
            [
                InlineKeyboardButton(text='🔗 Получить ID админа', url='https://t.me/username_to_id_bot'),
            ],
            [
                InlineKeyboardButton(text='◀️', callback_data='back_to_admins_menu'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_add_wait_menu(admin_id: int | str) -> InlineKeyboardMarkup:
        keyboard = [
            [
                InlineKeyboardButton(text='🚫 Отменить', callback_data='back_to_admins_menu'),
                InlineKeyboardButton(text='✅ Подтвердить', callback_data=f'admin_add-{admin_id}'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_del_wait_menu(admin_id: int | str) -> InlineKeyboardMarkup:
        keyboard = [
            [
                InlineKeyboardButton(text='🚫 Отменить', callback_data='back_to_admins_menu'),
                InlineKeyboardButton(text='🗑 Уволить', callback_data=f'admin_del-{admin_id}'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )
