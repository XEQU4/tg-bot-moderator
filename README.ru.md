# tg-bot-moderator

[![CI](https://github.com/XEQU4/tg-bot-moderator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/XEQU4/tg-bot-moderator/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![aiogram 3](https://img.shields.io/badge/aiogram-3-2CA5E0?logo=telegram&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-asyncpg-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-FSM%20%2B%20jobs-DC382D?logo=redis&logoColor=white)
[![MIT License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

[English](./README.md) | **Русский**

Telegram-бот, который модерирует сразу несколько групп. Админы показывают ему, что банить, отправляя примеры в личку, а бот удаляет похожие сообщения в группах и запрещает отправителю писать **во всех** подключённых группах.

Сделан на заказ на aiogram 3 с PostgreSQL и Redis.

## Скриншоты

<p align="center">
  <img src="docs/screenshots/menu.png" width="49%" alt="Меню владельца">
  <img src="docs/screenshots/regex.png" width="49%" alt="Регулярные выражения">
</p>
<p align="center"><sub>Меню владельца · регулярки: вкл/выкл и мгновенный бан</sub></p>

<p align="center">
  <img src="docs/screenshots/ban-report.png" width="49%" alt="Отчёт о бане и разбан">
  <img src="docs/screenshots/banned-content.png" width="49%" alt="Сохранённые сообщения бана">
</p>
<p align="center"><sub>Отчёт о бане по группам и /unban · сохранённые сообщения бана</sub></p>

## Возможности

- **Бан по примеру.** Отправь или перешли боту сообщение и выбери, что банить. Любой, кто потом отправит такой же контент в подключённую группу, получит бан:
  - фото, видео, стикер, гифку, голосовое или документ. Сравнивается сам файл, поэтому один и тот же файл с разных аккаунтов ловится; другой файл (стикер из другого пака, перекодированное видео) нужно добавить отдельно;
  - текст: полное совпадение или текст как часть сообщения;
  - все ссылки из сообщения.
- **Регулярные выражения** для ссылок на Telegram, любых URL, email, телефонов, криптокошельков и ссылок на соцсети. Каждое можно включить или выключить и выбрать действие: только удалить сообщение или ещё и запретить писать.
- **Общий бан-лист для всех групп.** Забаненному сразу запрещается писать везде, а его сообщения за последние 48 часов удаляются во всех группах (более старые Telegram удалять ботам не даёт). Всё, что он успеет отправить позже, тоже удаляется.
- **Проверяются и отредактированные сообщения**, так что чистое сообщение нельзя потом превратить в спам.
- Сообщения владельца, админов бота и админов самой группы не проверяются.
- **Инлайн-меню** со списками забаненных, сообщений бана, регулярок, групп и (для владельца) админов бота, с постраничным просмотром и подтверждением каждого изменения.
- **Команды:** `/menu`, `/ban <user_id>`, `/unban <user_id>`, `/get_msg <id>`, `/del_msg <id>`.
- Владелец и админы получают отчёт о каждом бане.
- Логи по дням с автоматической очисткой старше 30 дней.

## Роли

| Роль | Что может |
| --- | --- |
| Владелец (`OWNER` в `.env`) | Всё, плюс добавлять и убирать админов бота |
| Админ | Управлять сообщениями бана, регулярками, забаненными и группами |

## Быстрый старт (Docker)

1. Создай бота у [@BotFather](https://t.me/BotFather) и скопируй токен.
2. Склонируй проект и создай `.env`:

   ```sh
   git clone https://github.com/XEQU4/tg-bot-moderator.git
   cd tg-bot-moderator
   cp .env.example .env
   ```

   Укажи `BOT_TOKEN` и свой Telegram ID в `OWNER`. Адреса базы и Redis Compose подставит сам.
3. Запусти:

   ```sh
   docker compose up -d --build
   docker compose logs -f bot
   ```

## Запуск без Docker

Нужны Python 3.13, [uv](https://docs.astral.sh/uv/), PostgreSQL и Redis.

```sh
uv sync
cp .env.example .env   # заполни BOT_TOKEN, OWNER и адреса базы и Redis
uv run python bot.py
```

Таблицы создаются автоматически при первом запуске.

## Подключение группы

1. Добавь бота в группу и сделай админом с правами **Удаление сообщений** и **Блокировка пользователей**.
2. Открой `/menu` → **🗃 Группы** → **➕** и отправь ID группы (с `-100` или без).

Группы можно также перечислить в `GROUPS` в `.env` до первого запуска.

## Настройки

| Переменная | Обязательна | Назначение |
| --- | --- | --- |
| `BOT_TOKEN` | да | Токен от @BotFather |
| `OWNER` | да | Telegram ID владельца |
| `ADMINS` | нет | Начальные админы бота через `/` |
| `GROUPS` | нет | Начальные ID групп через `/` |
| `POSTGRES_URL` | да | `postgres://user:password@host:5432/db` |
| `REDIS_URL` | да | Redis для состояний FSM |
| `REDIS_URL_SCHEDULER` | да | База Redis для задач планировщика |

`ADMINS` и `GROUPS` читаются только при первом запуске, дальше ими управляют из меню бота.

## Структура проекта

```text
bot.py                 # точка входа
app/
├── config.py          # настройки из .env, регулярки и команды по умолчанию
├── db/                # пул asyncpg, таблицы, запросы
├── filters/           # фильтры ролей и групп
├── handlers/          # меню админов, команды, модерация в группах
├── keyboards/         # инлайн-клавиатуры
├── logging_setup/     # логи с ротацией
├── middlewares/       # логирование апдейтов
├── redis/             # хранилище FSM
├── scheduler/         # задача при старте: синхронизация админов и меню команд
└── utils/             # разбор сообщений, действия модерации, история за 48 часов, уведомления
tests/                 # юнит-тесты (Telegram, база и Redis не нужны)
```

## Разработка

```sh
uv sync
uv run pytest
uv run ruff check .
```

## Лицензия

[MIT](LICENSE) · [XEQU4](https://github.com/XEQU4)
