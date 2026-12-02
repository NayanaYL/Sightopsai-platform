
from fastapi import APIRouter, Depends, HTTPException

from pymongo.errors import PyMongoError

from app.schemas.user import (
    LoginRequest,
    LoginResponse,
    UserResponse
)

from app.services.user_service import authenticate_user

from app.core.security import (
    create_access_token,
    get_current_user
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


@router.post(
    "/login",
    response_model=LoginResponse
)
def login(data: LoginRequest):

    try:

        user = authenticate_user(
            data.email,
            data.password
        )

    except PyMongoError:

        raise HTTPException(
            status_code=503,
            detail="Authentication database unavailable"
        )

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        user["id"]
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(**user)
    }


@router.get(
    "/me",
    response_model=UserResponse
)
def current_user(
    user: dict = Depends(get_current_user)
):

    return UserResponse(**user)
