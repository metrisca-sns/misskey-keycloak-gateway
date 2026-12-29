from .models import KeycloakMisskeyToken, ComsumedJwtID
from .core import http, Session
import sqlalchemy as sa
from config import KEYCLOAK_CLIENT_ID, KEYCLOAK_DOMAIN, KEYCLOAK_REALM
import fastapi
from urllib.parse import parse_qs
from pyjwt_key_fetcher import AsyncKeyFetcher
from fastapi.exceptions import HTTPException
import jwt
from fastapi.responses import Response

@http.post('/_keycloak/backchannel-logout')
async def logout(req: fastapi.Request):
    # Get logout token
    if req.headers.get("Content-Type") != "application/x-www-form-urlencoded":
        raise HTTPException(400, detail="Invalid request")
    body = parse_qs(await req.body())
    if b"logout_token" not in body or len(logout_token := body[b"logout_token"]) != 1:
        raise HTTPException(400, detail="Invalid request")
    logout_token = logout_token[0].decode("ascii")
    # Validate logout token
    akf = AsyncKeyFetcher(valid_issuers=f"https://{KEYCLOAK_DOMAIN}/realms/{KEYCLOAK_REALM}")
    async with akf._http_client.session:
        key = await akf.get_key(logout_token)
        logout_token = jwt.decode(
            logout_token,
            **key,
            issuer=f"https://{KEYCLOAK_DOMAIN}/realms/{KEYCLOAK_REALM}",
            options={"require": ["iss", "sub", "aud", "exp", "iat", "jti", "events", "sid"]},
            audience=KEYCLOAK_CLIENT_ID,
            leeway=10,
        )
    sub = str(logout_token["sub"])
    jti = str(logout_token["jti"])
    sid = str(logout_token["sid"])
    exp = int(logout_token["exp"])
    async with Session() as session:
        jti_accepted = await session.scalar(
            sa.select(sa.func.count())
            .where(ComsumedJwtID.jti == jti)
            .where(ComsumedJwtID.role == "oidc.logout")
        )
        if jti_accepted is not None and jti_accepted > 0:
            raise HTTPException(400, detail="Invalid request")
        session.add(ComsumedJwtID(
            jti=jti,
            role="oidc.logout",
            expires=(exp + 30),
        ))
        await session.execute(
            sa.delete(KeycloakMisskeyToken)
            .where(KeycloakMisskeyToken.kc_uid == sub)
            .where(KeycloakMisskeyToken.kc_sid == sid)
        )
        await session.commit()
    return Response(status_code=204)
