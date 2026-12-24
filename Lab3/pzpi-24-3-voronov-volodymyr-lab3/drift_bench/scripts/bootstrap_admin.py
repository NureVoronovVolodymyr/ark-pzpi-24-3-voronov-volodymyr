"""Create a single system administrator in a fresh database."""

from getpass import getpass

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select

import models
from constants import RoleName
from database import SessionLocal, initialize_database
from utils.security import hash_password


def main() -> None:
    initialize_database()
    email = str(
        TypeAdapter(EmailStr).validate_python(
            input("Administrator email: ").strip()
        )
    )
    full_name = input("Administrator full name: ").strip()
    if not 2 <= len(full_name) <= 150:
        raise ValueError("Full name must contain between 2 and 150 characters")

    password = getpass("Administrator password (8-128 characters): ")
    if not 8 <= len(password) <= 128:
        raise ValueError("Password must contain between 8 and 128 characters")
    if password != getpass("Confirm password: "):
        raise ValueError("Passwords do not match")

    db = SessionLocal()
    try:
        if db.scalar(select(models.Role.id).limit(1)) is not None:
            raise RuntimeError("Bootstrap requires a database without existing roles")
        if db.scalar(select(models.User.id).limit(1)) is not None:
            raise RuntimeError("Bootstrap requires a database without existing users")

        role = models.Role(
            name=RoleName.SYS_ADMIN.value,
            description="System administrator",
        )
        db.add(role)
        db.flush()
        db.add(
            models.User(
                role_id=role.id,
                email=email,
                password_hash=hash_password(password),
                full_name=full_name,
            )
        )
        db.commit()
        print("Bootstrap administrator created.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
