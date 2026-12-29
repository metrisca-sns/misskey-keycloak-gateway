from .core import http, Session
import sqlalchemy as sa
from .models import AuthorizeSession, ComsumedJwtID
import contextlib, traceback, asyncio, time
from python_aid import aidx
import fastapi

async def check_authorize_session():
    await asyncio.sleep(7.0)
    while True:
        try:
            async with Session() as session:
                await session.execute(
                    sa.delete(AuthorizeSession)
                    .where(AuthorizeSession.state_id < aidx.genAidx(time.time() - 3600).lower())
                )
                await session.commit()
        except KeyboardInterrupt: return
        except asyncio.CancelledError: return
        except Exception as e:
            traceback.print_exception(e)
        await asyncio.sleep(20.0)

async def check_comsumed_jwt():
    await asyncio.sleep(3.0)
    while True:
        try:
            async with Session() as session:
                await session.execute(
                    sa.delete(ComsumedJwtID)
                    .where(ComsumedJwtID.expires < int(time.time()))
                )
                await session.commit()
        except KeyboardInterrupt: return
        except asyncio.CancelledError: return
        except Exception as e:
            traceback.print_exception(e)
        await asyncio.sleep(20.0)

@contextlib.asynccontextmanager
async def lifespan(_):
    asyncio.create_task(check_authorize_session())
    asyncio.create_task(check_comsumed_jwt())
    yield

http.include_router(fastapi.APIRouter(lifespan=lifespan))
