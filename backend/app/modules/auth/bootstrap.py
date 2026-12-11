"""Run interactively: python -m app.modules.auth.bootstrap"""

from getpass import getpass

from sqlalchemy import select, text

from app.db.session import session_factory
from app.modules.auth.models import User
from app.modules.auth.schemas import CreateUser
from app.modules.auth.security import hash_password


def main():
    username = input("Initial Admin username: ").strip().lower()
    password = getpass("Password (12+ characters): ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")
    body = CreateUser(username=username, password=password, role="Admin")
    with session_factory()() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(7214901)"))
        if db.scalar(select(User.id).where(User.role == "Admin")):
            raise SystemExit("An Admin already exists; use authenticated user management.")
        db.add(
            User(username=body.username, role=body.role, password_hash=hash_password(body.password))
        )
        db.commit()
    print("Initial Admin created.")


if __name__ == "__main__":
    main()
