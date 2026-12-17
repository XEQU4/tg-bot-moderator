import os

# app.config reads these at import time; tests never contact Telegram, PostgreSQL or Redis.
os.environ.setdefault("OWNER", "1")
os.environ.setdefault("ADMINS", "2/3")
os.environ.setdefault("GROUPS", "-1001")
os.environ.setdefault("BOT_TOKEN", "123456:TEST-token")
os.environ.setdefault("POSTGRES_URL", "postgres://user:pass@localhost:5432/test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("REDIS_URL_SCHEDULER", "redis://localhost:6379/1")
