from fastapi.security import OAuth2PasswordBearer

from server.core.security.permissions import Permissions

TOKEN_URL = "/api/auth/v1/sign-in"

security_scheme = OAuth2PasswordBearer(tokenUrl=TOKEN_URL, scopes=Permissions.as_dict())

# Для маршрутов, открытых анонимам: без заголовка Authorization вернёт None вместо 401
optional_security_scheme = OAuth2PasswordBearer(
    tokenUrl=TOKEN_URL, scopes=Permissions.as_dict(), auto_error=False
)
