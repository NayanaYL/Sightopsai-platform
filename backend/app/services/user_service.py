
from pwdlib import PasswordHash

from app.database import users_collection


password_hasher = PasswordHash.recommended()


def hash_password(password: str):

    return password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str
):

    return password_hasher.verify(
        password,
        password_hash
    )


def get_user_by_email(email: str):

    return users_collection.find_one(
        {"email": email.strip().lower()},
        {"_id": 0}
    )


def get_user_by_id(user_id: str):

    return users_collection.find_one(
        {"id": user_id},
        {"_id": 0}
    )


def authenticate_user(
    email: str,
    password: str
):

    user = get_user_by_email(email)

    if user is None:
        return None

    if not user.get("is_active", False):
        return None

    if not verify_password(
        password,
        user["password_hash"]
    ):
        return None

    return user
