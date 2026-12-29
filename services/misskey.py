from config import MISSKEY_DB
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
import aiohttp
from config import MISSKEY_DOMAIN, MISSKEY_INTERNA_ACCESS

engine = create_async_engine(MISSKEY_DB)

async def get_user_token(userId: str) -> str:
    async with engine.begin() as conn:
        token = await conn.scalar(
            sa.select(sa.column("token"))
            .select_from(sa.table("user"))
            .where(sa.column("id") == sa.literal(userId))
        )
        if not isinstance(token, str):
            raise ValueError("Invalid user token. Database broken?")
        return token

async def get_user_token_and_set_avatar(userId: str, picture: str) -> str:
    async with engine.begin() as conn:
        token = await conn.scalar(
            sa.select(sa.column("token"))
            .select_from(sa.table("user"))
            .where(sa.column("id") == sa.literal(userId))
        )
        if not isinstance(token, str):
            raise ValueError("Invalid user token. Database broken?")
        await conn.execute(
            sa.update(sa.table("user"))
            .where(sa.column("id") == sa.literal(userId))
            .values(avatarUrl=picture)
        )
        await conn.commit()
        return token

async def get_root_token():
    async with engine.begin() as conn:
        token = await conn.scalar(
            sa.select(sa.column("token"))
            .select_from(sa.table("user"))
            .where(sa.column("id") == (
                sa.select(sa.column('rootUserId'))
                .select_from(sa.table('meta'))
                .limit(1)
                .scalar_subquery()
            ))
        )
        if not isinstance(token, str):
            raise ValueError("Invalid root token. Database broken?")
        return token

class DuplicatedUsername(Exception): ...

async def register_account(login: str, password: str, root_token: str):
    async with aiohttp.ClientSession() as session:
        result = await session.post(
            url=f"{MISSKEY_INTERNA_ACCESS}/api/admin/accounts/create",
            headers={"Host": f"{MISSKEY_DOMAIN}:443"},
            json={
                "username": login,
                "password": password,
                "i": root_token,
            },
        )
        if result.status == 500:
            error = await result.read()
            if b'"message": "DUPLICATED_USERNAME"' in error:
                raise DuplicatedUsername()
        result.raise_for_status()
        return await result.json()
