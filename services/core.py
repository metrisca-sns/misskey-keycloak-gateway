from config import GATEWAY_DB
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import contextlib
from .models import ORMBase
import fastapi

engine = create_async_engine(GATEWAY_DB)
Session = async_sessionmaker(engine)

@contextlib.asynccontextmanager
async def lifespan(_):
    async with engine.begin() as c:
        await c.run_sync(ORMBase.metadata.create_all)
        del c
    yield

http = fastapi.FastAPI(lifespan=lifespan)