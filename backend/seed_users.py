
from uuid import uuid4
from datetime import datetime, timezone
from getpass import getpass

from app.database import (
    users_collection,
    check_database_connection
)

from app.services.user_service import hash_password


def seed_user():

    print("=" * 50)
    print("SightOpsAI - Operator Account Setup")
    print("=" * 50)

    if not check_database_connection():
        print("MongoDB connection failed.")
        return

    print("MongoDB connected successfully.")

    users_collection.create_index(
        "email",
        unique=True
    )

    users_collection.create_index(
        "id",
        unique=True
    )

    email = "operator@sightops.ai"

    existing_user = users_collection.find_one(
        {"email": email}
    )

    if existing_user:
        print("Operator account already exists.")
        return

    password = getpass(
        "Enter new operator password: "
    )

    confirm_password = getpass(
        "Confirm operator password: "
    )

    if password != confirm_password:
        print("Passwords do not match.")
        return

    if len(password) < 12:
        print(
            "Password must contain at least "
            "12 characters."
        )
        return

    current_time = datetime.now(
        timezone.utc
    ).isoformat()

    user = {
        "id": str(uuid4()),
        "name": "Operator",
        "email": email,
        "password_hash": hash_password(password),
        "role": "Operator",
        "is_active": True,
        "created_at": current_time,
        "updated_at": current_time
    }

    users_collection.insert_one(user)

    print("-" * 50)
    print("Operator account created successfully!")
    print(f"Email: {email}")
    print("Role: Operator")
    print("Password stored securely as Argon2 hash.")
    print("=" * 50)


if __name__ == "__main__":
    seed_user()
