# tg-bot-moderator

[![CI](https://github.com/XEQU4/tg-bot-moderator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/XEQU4/tg-bot-moderator/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![aiogram 3](https://img.shields.io/badge/aiogram-3-2CA5E0?logo=telegram&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-asyncpg-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-FSM%20%2B%20jobs-DC382D?logo=redis&logoColor=white)
[![MIT License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

**English** | [Русский](./README.ru.md)

A Telegram bot that moderates several groups at once. Admins teach it what to ban by sending examples in a private chat; the bot deletes matching messages in the groups and mutes the sender in **all** connected groups.

Built as a commissioned project on aiogram 3 with PostgreSQL and Redis.

## Screenshots

<p align="center">
  <img src="docs/screenshots/menu.png" width="49%" alt="Owner menu">
  <img src="docs/screenshots/regex.png" width="49%" alt="Regex filters">
</p>
<p align="center"><sub>Owner menu · regex filters: on/off and instant ban</sub></p>

<p align="center">
  <img src="docs/screenshots/ban-report.png" width="49%" alt="Ban report and unban">
  <img src="docs/screenshots/banned-content.png" width="49%" alt="Saved ban examples">
</p>
<p align="center"><sub>Ban report with groups and /unban · saved ban examples</sub></p>

## Features

- **Ban messages by example.** Send or forward a message to the bot and choose what to ban. Anyone who later posts the same content in a connected group is banned:
  - a photo, video, sticker, GIF, voice message or document. The file itself is compared, so the same file sent from different accounts is caught; a different file (a sticker from another pack, a re-encoded video) has to be added separately;
  - text: an exact match, or the text as part of a message;
  - every link in the message.
- **Regex filters** for Telegram links, any URLs, e-mails, phone numbers, crypto wallets and social network links. Each one can be turned on or off, and can either just delete the message or also mute the sender.
- **One ban list for all groups.** A banned user is muted everywhere at once, and their messages from the last 48 hours are deleted in every group (Telegram does not let bots delete older messages). Anything they still manage to send later is deleted too.
- **Edited messages are checked too**, so a clean message cannot be edited into spam later.
- The owner, bot admins and the group's own admins are never moderated.
- **Inline admin menu** with paginated lists of banned users, ban messages, regexes, groups and (for the owner) bot admins, with confirmation for every change.
- **Commands:** `/menu`, `/ban <user_id>`, `/unban <user_id>`, `/get_msg <id>`, `/del_msg <id>`.
- Owner and admins get a report every time someone is banned.
- Daily rotated logs with automatic cleanup after 30 days.

## Roles

| Role | Can do |
| --- | --- |
| Owner (`OWNER` in `.env`) | Everything, plus add and remove bot admins |
| Admin | Manage ban messages, regexes, banned users and groups |

## Quick start (Docker)

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Clone the project and create `.env`:

   ```sh
   git clone https://github.com/XEQU4/tg-bot-moderator.git
   cd tg-bot-moderator
   cp .env.example .env
   ```

   Set `BOT_TOKEN` and your Telegram ID in `OWNER`. Database and Redis addresses are set by Compose.
3. Start it:

   ```sh
   docker compose up -d --build
   docker compose logs -f bot
   ```

## Run without Docker

Requires Python 3.13, [uv](https://docs.astral.sh/uv/), PostgreSQL and Redis.

```sh
uv sync
cp .env.example .env   # fill in BOT_TOKEN, OWNER and the database/Redis URLs
uv run python bot.py
```

Tables are created automatically on the first start.

## Connecting a group

1. Add the bot to the group and make it an admin with **Delete messages** and **Ban users** rights.
2. Open `/menu` → **🗃 Группы** → **➕** and send the group ID (with or without `-100`).

Groups can also be listed in `GROUPS` in `.env` before the first start.

## Configuration

| Variable | Required | Purpose |
| --- | --- | --- |
| `BOT_TOKEN` | yes | Token from @BotFather |
| `OWNER` | yes | Telegram ID of the owner |
| `ADMINS` | no | Initial bot admins, separated by `/` |
| `GROUPS` | no | Initial group IDs, separated by `/` |
| `POSTGRES_URL` | yes | `postgres://user:password@host:5432/db` |
| `REDIS_URL` | yes | Redis for FSM state |
| `REDIS_URL_SCHEDULER` | yes | Redis database for scheduler jobs |

`ADMINS` and `GROUPS` are only read on the first start; after that, manage them from the bot menu.

## Project structure

```text
bot.py                 # entry point
app/
├── config.py          # .env settings, default regexes and bot commands
├── db/                # asyncpg pool, tables, queries
├── filters/           # role and group filters
├── handlers/          # admin menu, commands, group moderation
├── keyboards/         # inline keyboards
├── logging_setup/     # rotating logs
├── middlewares/       # update logging
├── redis/             # FSM storage
├── scheduler/         # startup job: admin sync and command menu
└── utils/             # message parsing, moderation actions, 48-hour history, notifications
tests/                 # unit tests (no Telegram, database or Redis needed)
```

## Development

```sh
uv sync
uv run pytest
uv run ruff check .
```

## License

[MIT](LICENSE) · [XEQU4](https://github.com/XEQU4)
