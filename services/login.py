from .models import AuthorizeSession, KeycloakMisskeyToken, KeycloakUser
from .core import http, Session
import sqlalchemy as sa
from .misskey import register_account, get_root_token, get_user_token, DuplicatedUsername
from python_aid import aidx
from .algos import generate_random_token, generate_random_base64, sha256_base64, base64url_decode, generate_random_lower
import uuid
from config import MISSKEY_DOMAIN, KEYCLOAK_CLIENT_ID, KEYCLOAK_CLIENT_SECRET, KEYCLOAK_DOMAIN, KEYCLOAK_REALM, TOKEN_HMAC_KEY, PRESERVED_USERNAME
from urllib.parse import urlencode
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.exceptions import HTTPException
import re, time, aiohttp, jwt, json, hmac
import random
from .picture import fetch_picture

@http.get("/_keycloak/login")
async def login_startup(is_popup: bool = False, target: str = "", kc_idp_hint: str = ""):
    if target not in ("popup", "normal", "android-v1"):
        target = ("popup" if is_popup else "normal")
    async with Session() as session:
        state_id = aidx.genAidx().lower()
        state_secret = generate_random_token(20)
        nonce = str(uuid.uuid4())
        code_verifier = generate_random_base64(43)
        session.add(AuthorizeSession(
            state_id=state_id,
            state_secret=state_secret,
            nonce=nonce,
            code_verifier=code_verifier,
            target=target,
        ))
        await session.commit()
    # Composing request
    query = {
        "state": f"{state_id}{state_secret}",
        "nonce": nonce,
        "code_challenge": sha256_base64(code_verifier),
        "code_challenge_method": "S256",
        "redirect_uri": f"https://{MISSKEY_DOMAIN}/_keycloak/callback",
        "client_id": KEYCLOAK_CLIENT_ID,
        "scope": "openid profile email",
        "response_type": "code",
    }
    if kc_idp_hint != "":
        query["kc_idp_hint"] = kc_idp_hint
    return RedirectResponse(f"https://{KEYCLOAK_DOMAIN}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/auth?{urlencode(query)}", 303)

def derivate_username(preferred_username: str):
    yield preferred_username
    # range 1~10
    for i in range(1, 11):
        yield f"{preferred_username}{i}"
    # range 10~100
    for i in range(10, 110, 10):
        z = (i + random.randint(0, 9))
        yield f"{preferred_username}{z}"
    # range 100~1000
    for i in range(100, 1100, 100):
        z1 = z2 = (i + random.randint(0, 99))
        while z1 == z2:
            z2 = (i + random.randint(0, 99))
        yield f"{preferred_username}{z1}"
        yield f"{preferred_username}{z2}"
    # range 1000~10000
    for i in range(1000, 11000, 1000):
        z1 = z2 = z3 = (i + random.randint(0, 999))
        while z1 == z2:
            z2 = (i + random.randint(0, 999))
        while (z1 == z3) or (z2 == z3):
            z3 = (i + random.randint(0, 999))
        yield f"{preferred_username}{z1}"
        yield f"{preferred_username}{z2}"
        yield f"{preferred_username}{z3}"
    # Abandon. random username.
    while True:
        yield generate_random_lower(16)

async def auto_register(preferred_username: str):
    root_token = await get_root_token()
    password = generate_random_token(18)
    for username in derivate_username(preferred_username):
        if username in PRESERVED_USERNAME:
            continue
        try:
            return await register_account(username, password, root_token)
        except DuplicatedUsername:
            pass
    raise RuntimeError("What happen?")

@http.get("/_keycloak/callback")
async def login_callback(state: str, code: str):
    if not re.match(r'^[a-z0-9]{16}[a-zA-Z0-9]{20}$', state):
        raise HTTPException(404, detail="State not found")
    state_id, state_secret = state[:16], state[16:]
    state_time = (time.time() - aidx.parseAidx(state_id).timestamp())
    if not (-10 <= state_time <= 3600):
        raise HTTPException(404, detail="State not found")
    async with Session() as session:
        result = (await session.execute(
            sa.select(
                AuthorizeSession.nonce,
                AuthorizeSession.code_verifier,
                AuthorizeSession.target,
            )
            .where(AuthorizeSession.state_id == state_id)
            .where(AuthorizeSession.state_secret == state_secret)
        )).fetchone()
        if result is None:
            raise HTTPException(404, detail="State not found")
        nonce, code_verifier, target = result._tuple()
        await session.execute(
            sa.delete(AuthorizeSession)
            .where(AuthorizeSession.state_id == state_id)
        )
        await session.commit()
    async with aiohttp.ClientSession() as client:
        result = await client.post(
            url=f"https://{KEYCLOAK_DOMAIN}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token",
            data=aiohttp.FormData({
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": code_verifier,
                "client_id": KEYCLOAK_CLIENT_ID,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "redirect_uri": f"https://{MISSKEY_DOMAIN}/_keycloak/callback",
                "client_assertion": jwt.encode({
                    "iss": KEYCLOAK_CLIENT_ID,
                    "sub": KEYCLOAK_CLIENT_ID,
                    "aud": f"https://{KEYCLOAK_DOMAIN}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token",
                    "iat": int(time.time()),
                    "exp": int(time.time() + 600),
                    "jti": str(uuid.uuid4()),
                }, KEYCLOAK_CLIENT_SECRET, algorithm="HS256"),
            }),
        )
        if result.status != 200:
            raise HTTPException(result.status, detail=f"Keycloak respond {result.status}")
        result = await result.json()
        id_token = json.loads(base64url_decode(str(result["id_token"]).split(".")[1]))
        if id_token["nonce"] != nonce:
            raise HTTPException(400, detail="Nonce mismatch")
        sub = str(id_token["sub"])
        sid = str(id_token["sid"])
    # Setup keycloak-side session
    is_register = False
    async with Session() as session:
        # Check user existence
        mi_uid = await session.scalar(
            sa.select(KeycloakUser.mi_uid)
            .where(KeycloakUser.kc_uid == sub)
        )
        if mi_uid is None:
            mi_uid = (await auto_register(id_token["preferred_username"]))["id"]
            session.add(KeycloakUser(
                kc_uid=sub,
                mi_uid=mi_uid,
            ))
            is_register = True
        # Check session existence
        mi_sid = await session.scalar(
            sa.select(KeycloakMisskeyToken.id)
            .where(KeycloakMisskeyToken.kc_uid == sub)
            .where(KeycloakMisskeyToken.kc_sid == sid)
        )
        if mi_sid is None:
            mi_sid = aidx.genAidx().lower()
            session.add(KeycloakMisskeyToken(
                id=mi_sid,
                kc_uid=sub,
                kc_sid=sid,
            ))
        await session.commit()
    # E-Mail
    verified_email = None
    if "email" in id_token and id_token.get("email_verified") is True:
        if not isinstance(verified_email := id_token["email"], str):
            verified_email = None
    # Pre-profile
    pre_profile = {}
    if is_register:
        if (nickname := id_token.get('nickname')):
            pre_profile["name"] = nickname
        if (birthdate := id_token.get('birthdate')) and re.match(r'^[1-9][0-9]{3}\-[0-1][1-9]\-[0-3][1-9]$', birthdate):
            pre_profile["birthday"] = birthdate
    # Setup misskey-side session
    mi_token = await get_user_token(mi_uid, set_email=verified_email, set_email_forced=is_register)
    if is_register and (picture := id_token.get('picture')):
        picture = await fetch_picture(picture, mi_token)
        if picture is None:
            pre_profile["avatarId"] = picture
    async with aiohttp.ClientSession() as client:
        if len(pre_profile) >= 1:
            result = await client.post(
                url=f"https://{MISSKEY_DOMAIN}/api/i/update",
                json={"i": mi_token, **pre_profile},
            )
            mi_profile = await result.json()
        else:
            result = await client.post(
                url=f"https://{MISSKEY_DOMAIN}/api/i",
                json={"i": mi_token},
            )
            mi_profile = await result.json()
    # Token
    token_sig = hmac.digest(TOKEN_HMAC_KEY, mi_sid.encode('utf-8') + mi_token.encode('utf-8'), "sha256").hex()
    mi_profile["token"] = f"kc_{mi_sid}_{token_sig}"
    with open("./loginer.js", "r", encoding="utf-8") as f:
        neojs = f.read()
    return HTMLResponse(f"""
<!DOCTYPE html>
<html><head><meta charset="utf-8"/><title>登录中...</title><meta name="x-target" value="{target}"/></head><body><h1>登录中...</h1>
<script>
window.userAccount = {json.dumps(mi_profile)};
{neojs}
</script></body></html>
""")
