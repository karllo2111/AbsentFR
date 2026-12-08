"""
Seed script to populate sample employees/users into the FaceAttend database.
Run with:
    cd backend
    .venv/bin/python scripts_seed_demo.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import SessionLocal
from app.models import User, Admin
from app.core.security import get_password_hash
from app.core.config import settings

def seed():
    db = SessionLocal()
    try:
        # 1. Ensure Admin exists
        admin = db.query(Admin).filter(Admin.username == settings.INITIAL_ADMIN_USERNAME).first()
        if not admin:
            admin = Admin(
                username=settings.INITIAL_ADMIN_USERNAME,
                password_hash=get_password_hash(settings.INITIAL_ADMIN_PASSWORD),
            )
            db.add(admin)
            print(f"[+] Admin '{settings.INITIAL_ADMIN_USERNAME}' created.")
        else:
            print(f"[*] Admin '{settings.INITIAL_ADMIN_USERNAME}' already exists.")

        db.flush()

        # 2. Seed sample users scoped to default admin
        sample_users = [
            {
                "admin_id": admin.id,
                "identity_number": "EMP001",
                "full_name": "Budi Santoso",
                "email": "budi.santoso@example.com",
                "department": "Engineering",
                "is_active": True,
            },
            {
                "admin_id": admin.id,
                "identity_number": "EMP002",
                "full_name": "Siti Aminah",
                "email": "siti.aminah@example.com",
                "department": "Human Resources",
                "is_active": True,
            },
            {
                "admin_id": admin.id,
                "identity_number": "EMP003",
                "full_name": "Ahmad Fauzi",
                "email": "ahmad.fauzi@example.com",
                "department": "Finance",
                "is_active": True,
            },
        ]

        for user_data in sample_users:
            existing = (
                db.query(User)
                .filter(
                    User.admin_id == admin.id,
                    User.identity_number == user_data["identity_number"],
                )
                .first()
            )
            if not existing:
                user = User(**user_data)
                db.add(user)
                print(f"[+] User '{user_data['full_name']}' ({user_data['identity_number']}) created.")
            else:
                print(f"[*] User '{user_data['full_name']}' already exists.")

        db.commit()
        print("\n[SUCCESS] Database populated with demo users!")
        print("You can now view them in the web dashboard or register their face profiles.")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Seeding failed: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed()
