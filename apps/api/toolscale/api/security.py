from __future__ import annotations

import time
import uuid

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def check_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def make_token(user_id: str, secret: str, ttl_minutes: int) -> str:
    now = int(time.time())
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + ttl_minutes * 60}, secret, algorithm="HS256")


def make_guest_token(secret: str, ttl_minutes: int) -> tuple[str, str]:
    uid = f"guest:{uuid.uuid4().hex}"
    return make_token(uid, secret, ttl_minutes), uid


async def current_user(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if cred is None:
        raise HTTPException(401, "missing token")
    try:
        data = jwt.decode(cred.credentials, request.app.state.deps.settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    return str(data["sub"])
