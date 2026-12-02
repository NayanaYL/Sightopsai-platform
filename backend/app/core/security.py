
import os
import jwt

from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from pymongo.errors import PyMongoError

from app.config import BASE_DIR
from app.services.user_service import get_user_by_id


JWT_SECRET = os.environ["JWT_SECRET"]

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_HOURS = 8


bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user_id: str):

    now = datetime.now(timezone.utc)

    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(
            hours=ACCESS_TOKEN_EXPIRE_HOURS
        )
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    )
):

    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    if credentials is None:
        raise unauthorized

    try:

        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["sub", "iat", "exp"]
            }
        )

        user_id = payload.get("sub")

        if not user_id:
            raise unauthorized

    except jwt.InvalidTokenError:
        raise unauthorized

    try:

        user = get_user_by_id(user_id)

    except PyMongoError:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    if user is None:
        raise unauthorized

    if not user.get("is_active", False):
        raise unauthorized

    return user
