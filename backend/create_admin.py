import argparse

from auth import hash_password
from database import SessionLocal
from models import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == args.email).first():
            raise SystemExit(f"User already exists: {args.email}")
        admin = User(
            email=args.email,
            full_name=args.full_name,
            hashed_password=hash_password(args.password),
            role="admin",
        )
        db.add(admin)
        db.commit()
        print(f"Created admin: {admin.email} (id={admin.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
