from config import MISSKEY_DB
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
import aiohttp
from config import MISSKEY_DOMAIN, MISSKEY_INTERNA_ACCESS
from sqlalchemy.orm import DeclarativeBase

ORMBase = type("ORMBase", (DeclarativeBase, ), {})

class User(ORMBase):
    __tablename__ = "user"
    id = sa.Column(sa.VARCHAR(32), primary_key=True)
    avatarUrl = sa.Column(sa.VARCHAR(1024), nullable=True)
    token = sa.Column(sa.CHAR(16), nullable=True)

class UserProfile(ORMBase):
    __tablename__ = "user_profile"
    userId = sa.Column(sa.VARCHAR(32), primary_key=True)
    email = sa.Column(sa.VARCHAR(128), nullable=True)
    emailVerified = sa.Column(sa.Boolean(), nullable=False)

class Meta(ORMBase):
    __tablename__ = "meta"
    id = sa.Column(sa.VARCHAR(32), primary_key=True)
    rootUserId = sa.Column(sa.VARCHAR(32), nullable=True)

engine = create_async_engine(MISSKEY_DB)

async def get_user_token(userId: str, *, set_picture: str | None = None, set_email: str | None = None, set_email_forced: bool = False) -> str:
    async with engine.begin() as conn:
        token = await conn.scalar(
            sa.select(User.token)
            .where(User.id == userId)
        )
        if not isinstance(token, str):
            raise ValueError("Invalid user token. Database broken?")
        if set_picture is not None:
            await conn.execute(
                sa.update(User)
                .where(User.id == userId)
                .values(avatarUrl=set_picture)
            )
        if set_email is not None:
            if set_email_forced:
                await conn.execute(
                    sa.update(UserProfile)
                    .where(UserProfile.userId == userId)
                    .values(email=set_email, emailVerified=True)
                )
            else:
                await conn.execute(
                    sa.update(UserProfile)
                    .where(UserProfile.userId == userId)
                    .where(UserProfile.email.is_(None))
                    .values(email=set_email, emailVerified=True)
                )
        await conn.commit()
        return token

async def get_root_token():
    async with engine.begin() as conn:
        token = await conn.scalar(
            sa.select(User.token)
            .where(User.id == (
                sa.select(Meta.rootUserId)
                .where(Meta.id == "x")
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
