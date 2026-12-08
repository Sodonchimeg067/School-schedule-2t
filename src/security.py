"""Authentication (JWT) ба authorization (эрхийн шалгалт). US-06, US-14."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src import config
from src.database import get_db
from src.models import User

_ITERATIONS = 200_000
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """PBKDF2-SHA256 + санамсаргүй salt. Хадгалах формат: pbkdf2$iter$salt$hash"""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS).hex()
    return f"pbkdf2${_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return hmac.compare_digest(check, digest)


def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=config.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def _unauthorized(msg: str):
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg,
                         headers={"WWW-Authenticate": "Bearer"})


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                     db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise _unauthorized("Нэвтрээгүй байна (Authorization: Bearer <token> шаардлагатай).")
    try:
        payload = jwt.decode(creds.credentials, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token-ий хугацаа дууссан байна. Дахин нэвтэрнэ үү.")
    except jwt.PyJWTError:
        raise _unauthorized("Token буруу байна.")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise _unauthorized("Хэрэглэгч олдсонгүй.")
    return user


def get_optional_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                      db: Session = Depends(get_db)) -> User | None:
    if creds is None:
        return None
    return get_current_user(creds, db)


def require_roles(*roles: str):
    """Тухайн endpoint-д зөвхөн заасан эрхтэй хэрэглэгч хандана, бусад нь 403."""
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Энэ үйлдлийг зөвхөн {', '.join(roles)} эрхтэй хэрэглэгч хийнэ.")
        return user
    return checker
