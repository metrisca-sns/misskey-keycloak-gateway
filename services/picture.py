import aiohttp
from config import MISSKEY_DOMAIN, MISSKEY_INTERNA_ACCESS
from urllib.parse import quote_plus
import io
import traceback

FILE_FORMATS = {
    "image/png": "png",
    "image/x-png": "png",
    "image/jpeg": "jpg",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/bmp": "bmp",
}

async def fetch_picture(picture: str, token: str) -> str | None:
    try:
        async with aiohttp.ClientSession() as session:
            # Receive image stream
            image = io.BytesIO()
            result = await session.get(
                url=f"{MISSKEY_INTERNA_ACCESS}/proxy/image.webp?url={quote_plus(picture)}",
            )
            if result.content_type not in FILE_FORMATS:
                return None
            iformat = FILE_FORMATS[result.content_type]
            result.raise_for_status()
            for chunk in result.content.iter_any():
                image.write(chunk)
                if image.tell() > (30 * 1024 * 1024):
                    return None
            # Send upload
            body = aiohttp.FormData()
            body.add_field("file", image, filename=f"kc-avatar.{iformat}", content_type=result.content_type)
            body.add_field("force", "true")
            result = await session.post(
                url=f"{MISSKEY_INTERNA_ACCESS}/api/drive/files/create",
                headers={"Authorization": f"Bearer {token}", "Host": f"{MISSKEY_DOMAIN}:443"},
                data=body,
            )
            result.raise_for_status()
            result = await result.json()
            return result["id"]
    except Exception as e:
        traceback.print_exception(e)
        return None
