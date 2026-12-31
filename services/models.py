import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase

ORMBase = type("ORMBase", (DeclarativeBase, ), {})

class KeycloakUser(ORMBase):
    __tablename__ = "keycloak_user"
    kc_uid = sa.Column(sa.String(), primary_key=True)
    mi_uid = sa.Column(sa.String(16), nullable=False, unique=True)

# Token: `kc_${id}_${ckpt}`
# ckpt = hex(HMAC(id || mi_token, key))
class KeycloakMisskeyToken(ORMBase):
    __tablename__ = "keycloak_misskey_token"
    id = sa.Column(sa.String(16), primary_key=True)
    kc_uid = sa.Column(sa.String(), nullable=False, index=True)
    kc_sid = sa.Column(sa.String(), nullable=False)
    __table_args__ = (
        sa.UniqueConstraint(kc_uid, kc_sid),
    )

class AuthorizeSession(ORMBase):
    __tablename__ = "authorize_session"
    state_id = sa.Column(sa.String(16), primary_key=True)
    state_secret = sa.Column(sa.Text(), nullable=False)
    code_verifier = sa.Column(sa.Text(), nullable=False)
    nonce = sa.Column(sa.Text(), nullable=False)
    is_popup = sa.Column(sa.Boolean(), nullable=False)

class ComsumedJwtID(ORMBase):
    __tablename__ = "comsumed_jwtid"
    role = sa.Column(sa.String(), primary_key=True)
    jti = sa.Column(sa.String(), primary_key=True)
    expires = sa.Column(sa.BigInteger(), nullable=False, index=True)
