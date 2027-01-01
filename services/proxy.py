from .core import http, Session
import sqlalchemy as sa
from .models import KeycloakMisskeyToken, KeycloakUser
import fastapi
from config import MISSKEY_DOMAIN, MISSKEY_INTERNA_ACCESS, TOKEN_HMAC_KEY
import aiohttp
from fastapi.responses import Response
import re
import hmac
from .misskey import get_user_token
from urllib.parse import urlencode, parse_qsl
import asyncio
import starlette.websockets

async def replace_token(token: str):
    if match := re.match(r'^kc_([a-z0-9]{16})_([a-f0-9]{64})$', token):
        token_id = match.group(1)
        token_bound = bytes.fromhex(match.group(2))
    else: return token
    async with Session() as session:
        mi_uid = await session.scalar(
            sa.select(KeycloakUser.mi_uid)
            .select_from(KeycloakMisskeyToken)
            .join(KeycloakUser, KeycloakUser.kc_uid == KeycloakMisskeyToken.kc_uid)
            .where(KeycloakMisskeyToken.id == token_id)
        )
        if mi_uid is None: return token
    mi_token = await get_user_token(mi_uid)
    actual_bound = hmac.digest(TOKEN_HMAC_KEY, token_id.encode('utf-8') + mi_token.encode('utf-8'), "sha256")
    if not hmac.compare_digest(token_bound, actual_bound):
        return token
    return mi_token

@http.post("/api/drive/files/create")
async def proxy_file_upload(
    file: fastapi.UploadFile,
    req: fastapi.Request,
    i: str | None = fastapi.Form(default=None),
    comment: str | None = fastapi.Form(default=None),
    folderId: str | None = fastapi.Form(default=None),
    force: bool = fastapi.Form(default=False),
    isSensitive: bool = fastapi.Form(default=False),
    name: str | None = fastapi.Form(default=None),
):
    async with aiohttp.ClientSession() as session:
        headers = {'Host': f"{MISSKEY_DOMAIN}:443"}
        body = aiohttp.FormData()
        body.add_field("file", file.file, filename=file.filename, content_type=file.content_type)
        if req.headers.get("Authorization", "").startswith("Bearer "):
            headers["Authorization"] = "Bearer " + await replace_token(req.headers["Authorization"][7:])
        elif i is not None:
            headers["Authorization"] = "Bearer " + (await replace_token(i))
        if name is not None:
            body.add_field("name", name)
        if comment is not None:
            body.add_field("comment", comment)
        if folderId is not None:
            body.add_field("folderId", folderId)
        if force:
            body.add_field("force", "true")
        if isSensitive:
            body.add_field("isSensitive", "true")
        response = await session.request(
            method=req.method,
            url=f"{MISSKEY_INTERNA_ACCESS}/api/drive/files/create",
            headers=headers,
            data=body,
        )
        return Response(await response.read(), response.status, media_type=response.content_type)

@http.get('/api/{path:path}')
@http.post('/api/{path:path}')
@http.put('/api/{path:path}')
@http.patch('/api/{path:path}')
@http.delete('/api/{path:path}')
@http.options('/api/{path:path}')
@http.head('/api/{path:path}')
async def proxy_api_request(req: fastapi.Request):
    async with aiohttp.ClientSession() as session:
        # Deliver request
        url = f"{MISSKEY_INTERNA_ACCESS}{req.url.path}"
        if (query := req.url.query.removeprefix("?")) != "":
            # Replace get parameters
            query = parse_qsl(query)
            for row in range(0, len(query)):
                if query[row][0] == "i":
                    query[row] = ("i", await replace_token(query[row][1]))
            url = f"{url}?{urlencode(query)}"
        # Headers
        headers = req.headers.mutablecopy()
        headers = {k.lower(): v for k, v in headers.items() if k.lower() in ("authorization", "content-type")}
        headers['host'] = f"{MISSKEY_DOMAIN}:443"
        # Replace authorization headers
        if headers.get("authorization", "").startswith("Bearer kc_"):
            headers["authorization"] = "Bearer " + await replace_token(headers["authorization"][7:])
        # Request
        if headers.get('content-type', '') == "application/json":
            # Replace body
            data = await req.json()
            if isinstance(data, dict) and isinstance(token := data.get("i"), str):
                data["i"] = await replace_token(token)
            response = await session.request(
                method=req.method,
                url=url,
                headers=headers,
                json=data,
            )
        else:
            response = await session.request(
                method=req.method,
                url=url,
                headers=headers,
                data=await req.body(),
            )
        return Response(await response.read(), response.status, media_type=response.content_type)

class WebSocketManager:
    def __init__(self, server: fastapi.WebSocket, client: aiohttp.ClientWebSocketResponse):
        self.server = server
        self.client = client
        self.c2s = asyncio.create_task(self._c2s_runner())
        self.s2c = asyncio.create_task(self._s2c_runner())
    async def _c2s_runner(self):
        try:
            while True:
                msg = await self.client.receive()
                if msg.type == aiohttp.WSMsgType.CLOSED:
                    await self.server.close(); break
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    await self.server.send_text(msg.data)
                else:
                    pass # Drop
        except starlette.websockets.WebSocketDisconnect as close:
            if not self.client.closed:
                await self.client.close(code=close.code, message=close.reason)
        finally:
            self.s2c.cancel()
    async def _s2c_runner(self):
        try:
            while True:
                await self.client.send_str(await self.server.receive_text())
        except starlette.websockets.WebSocketDisconnect as close:
            if not self.client.closed:
                await self.client.close(code=close.code, message=close.reason)
        finally:
            self.c2s.cancel()
    async def wait(self):
        await asyncio.gather(self.c2s, self.s2c)

@http.websocket('/streaming')
async def proxy_api_request(ws: fastapi.WebSocket):
    async with aiohttp.ClientSession() as session:
        # Deliver request
        url = f"{MISSKEY_INTERNA_ACCESS}/streaming"
        if (query := ws.url.query.removeprefix("?")) != "":
            # Replace get parameters
            query = parse_qsl(query)
            for row in range(0, len(query)):
                if query[row][0] == "i":
                    query[row] = ("i", await replace_token(query[row][1]))
            url = f"{url}?{urlencode(query)}"
        # Headers
        headers = ws.headers.mutablecopy()
        headers = {k.lower(): v for k, v in headers.items() if k.lower() in ("authorization", "content-type")}
        headers['host'] = f"{MISSKEY_DOMAIN}:443"
        # Replace authorization headers
        if headers.get("authorization", "").startswith("Bearer kc_"):
            headers["authorization"] = "Bearer " + await replace_token(headers["authorization"][7:])
        # Send request
        try:
            async with session.ws_connect(url, headers=headers) as cli:
                await ws.accept()
                manager = WebSocketManager(ws, cli)
                try:
                    await manager.wait()
                except asyncio.CancelledError:
                    pass # Drop it
        except aiohttp.WSServerHandshakeError as e:
            await ws.send_denial_response(Response(status_code=e.status))
