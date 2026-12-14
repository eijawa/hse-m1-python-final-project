from fastapi.security import OAuth2PasswordBearer

from server.core.security.permissions import Permissions

security_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/v1/sign-in", scopes=Permissions.as_dict()
)
