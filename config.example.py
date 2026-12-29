MISSKEY_DOMAIN = "mi.example.com"
MISSKEY_INTERNA_ACCESS = "http://misskey:3000"
KEYCLOAK_DOMAIN = "keycloak.example.com"
KEYCLOAK_REALM = "example"
KEYCLOAK_CLIENT_ID = ""
KEYCLOAK_CLIENT_SECRET = ""
MISSKEY_DB = "postgresql+asyncpg://misskey:123456@127.0.0.1/misskey"
GATEWAY_DB = "postgresql+asyncpg://misskey:123456@127.0.0.1/misskey-kc"
TOKEN_HMAC_KEY = b"[your_strong_secret_value]"
PRESERVED_USERNAME = [
    'admin', 'administrator', 'root', 'system', 'maintainer', 'host', 'mod', 'moderator', 'owner',
    'superuser', 'staff', 'auth', 'i', 'me', 'everyone', 'all', 'mention', 'mentions', 'example',
    'user', 'users', 'account', 'accounts', 'official', 'help', 'helps', 'support', 'supports',
    'info', 'information', 'informations', 'announce', 'announces', 'announcement', 'announcements',
    'notice', 'notification', 'notifications', 'dev', 'developer', 'developers', 'tech', 'misskey',
]