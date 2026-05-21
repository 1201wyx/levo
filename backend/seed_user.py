from app.db.database import SessionLocal
from app.models.models import User
from app.core.security import get_password_hash


def main() -> None:
    db = SessionLocal()
    try:
        username = "wyx"
        password = "123456"

        existing = db.query(User).filter(User.username == username).first()
        if existing:
            existing.password_hash = get_password_hash(password)
            db.commit()
            db.refresh(existing)
            print(f"seeded user id={existing.id} username={existing.username} email={existing.email}")
            return

        user = User(
            username=username,
            email="wyx@example.com",
            password_hash=get_password_hash(password),
            mbti_type="未知",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"seeded user id={user.id} username={user.username} email={user.email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
