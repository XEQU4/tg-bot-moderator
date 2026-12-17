import asyncpg
from asyncpg import Pool

from app.config import config


class CreatePool:

    def __init__(self, dsn: str):
        """
        :param dsn: str - 'postgres://<user>:<password>@<host>:<port>/<database>'
        """
        self.config: str = dsn
        self._pool = None  # Pool object

    async def get_pool(self) -> Pool:
        """
        :return: Pool object
        """
        if self._pool is None:
            raise RuntimeError("Database pool is not created: call create_pool() first")
        return self._pool

    async def create_pool(self) -> None:
        """
        Create and save the Pool object in the class CreatePool
        """
        self._pool = await asyncpg.create_pool(dsn=self.config)

    async def close_pool(self) -> None:
        """
        Closes the Pool object.
        """
        if self._pool is not None:
            await self._pool.close()
            self._pool = None


db = CreatePool(config.POSTGRES_URL)  # DataBase Object
