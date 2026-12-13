"""Create the first admin account from environment variables.

PowerShell:
  $env:ADMIN_NAME="Portal Admin"
  $env:ADMIN_EMAIL="admin@example.com"
  $env:ADMIN_PASSWORD="use-a-long-unique-password"
  python -m app.create_admin
"""
import os
from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password

def main():
    name = os.getenv("ADMIN_NAME", "Event Admin")
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or len(password) < 12:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD (at least 12 characters).")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            raise SystemExit("An account with this email already exists; no changes made.")
        db.add(User(name=name, email=email, password_hash=hash_password(password), role="admin"))
        db.commit()
        print(f"Admin account created: {email}")
    finally:
        db.close()

if __name__ == "__main__":
    main()
