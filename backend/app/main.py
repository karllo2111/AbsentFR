import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.models.admin import Admin
from app.models.setting import SystemSetting
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.face_profiles import router as face_profiles_router
from app.api.v1.attendance import router as attendance_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.settings import router as settings_router, seed_default_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("faceattend")


def _ensure_multi_tenant_schema(db: Session, default_admin_id: int) -> None:
    """Upgrades pre-existing tables safely if migrating from single-admin schema."""
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    if "admins" in tables:
        admin_cols = {c["name"] for c in inspector.get_columns("admins")}
        if "organization_name" not in admin_cols:
            db.execute(text("ALTER TABLE admins ADD COLUMN organization_name VARCHAR(120) NULL"))
            db.commit()

    if "attendance_records" in tables:
        att_cols = {c["name"] for c in inspector.get_columns("attendance_records")}
        if "check_out_at" not in att_cols:
            db.execute(text("ALTER TABLE attendance_records ADD COLUMN check_out_at DATETIME NULL"))
            db.commit()
        if "attendance_type" not in att_cols:
            db.execute(text("ALTER TABLE attendance_records ADD COLUMN attendance_type VARCHAR(10) NOT NULL DEFAULT 'CHECK_IN'"))
            db.commit()

    if "users" in tables:
        user_cols = {c["name"] for c in inspector.get_columns("users")}
        if "admin_id" not in user_cols:
            db.execute(text("ALTER TABLE users ADD COLUMN admin_id INTEGER NULL"))
            db.execute(text("UPDATE users SET admin_id = :aid WHERE admin_id IS NULL"), {"aid": default_admin_id})
            db.execute(text("ALTER TABLE users MODIFY COLUMN admin_id INTEGER NOT NULL"))
            # Drop old global unique constraints/indexes if present
            for idx_name in ("ix_users_identity_number", "ix_users_email", "identity_number", "email"):
                try:
                    db.execute(text(f"ALTER TABLE users DROP INDEX {idx_name}"))
                except Exception:
                    pass
            try:
                db.execute(text("ALTER TABLE users ADD CONSTRAINT fk_users_admin_id FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE"))
            except Exception:
                pass
            try:
                db.execute(text("ALTER TABLE users ADD CONSTRAINT uq_admin_identity_number UNIQUE (admin_id, identity_number)"))
            except Exception:
                pass
            try:
                db.execute(text("ALTER TABLE users ADD CONSTRAINT uq_admin_email UNIQUE (admin_id, email)"))
            except Exception:
                pass
            db.commit()

    if "system_settings" in tables:
        setting_cols = {c["name"] for c in inspector.get_columns("system_settings")}
        if "admin_id" not in setting_cols:
            db.execute(text("ALTER TABLE system_settings ADD COLUMN admin_id INTEGER NULL"))
            db.execute(text("UPDATE system_settings SET admin_id = :aid WHERE admin_id IS NULL"), {"aid": default_admin_id})
            db.execute(text("ALTER TABLE system_settings MODIFY COLUMN admin_id INTEGER NOT NULL"))
            for idx_name in ("ix_system_settings_key", "key"):
                try:
                    db.execute(text(f"ALTER TABLE system_settings DROP INDEX {idx_name}"))
                except Exception:
                    pass
            try:
                db.execute(text("ALTER TABLE system_settings ADD CONSTRAINT fk_settings_admin_id FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE"))
            except Exception:
                pass
            try:
                db.execute(text("ALTER TABLE system_settings ADD CONSTRAINT uq_admin_setting_key UNIQUE (admin_id, `key`)"))
            except Exception:
                pass
            db.commit()


def init_db(db: Session) -> None:
    """Creates database tables and seeds initial administrator and settings."""
    Base.metadata.create_all(bind=engine)

    # Ensure organization_name column exists before querying Admin ORM
    inspector = inspect(engine)
    if "admins" in inspector.get_table_names():
        admin_cols = {c["name"] for c in inspector.get_columns("admins")}
        if "organization_name" not in admin_cols:
            db.execute(text("ALTER TABLE admins ADD COLUMN organization_name VARCHAR(120) NULL"))
            db.commit()

    # Seed default admin if absent
    admin = db.query(Admin).filter(Admin.username == settings.INITIAL_ADMIN_USERNAME).first()
    if not admin:
        logger.info(f"Seeding initial administrator '{settings.INITIAL_ADMIN_USERNAME}'...")
        admin = Admin(
            username=settings.INITIAL_ADMIN_USERNAME,
            password_hash=get_password_hash(settings.INITIAL_ADMIN_PASSWORD),
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        logger.info("Administrator seeded successfully.")

    _ensure_multi_tenant_schema(db, admin.id)

    # Seed initial system settings for default admin if absent
    seed_default_settings(db, admin.id)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure database tables & seed data are initialized
    logger.info("Starting FaceAttend API...")
    try:
        db = SessionLocal()
        init_db(db)
        db.close()
    except Exception as e:
        logger.warning(f"Database initialization warning on startup (will retry on first request): {e}")
    yield
    logger.info("Shutting down FaceAttend API...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# Configure CORS
origins = settings.cors_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API v1 routes
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(users_router, prefix=settings.API_V1_STR)
app.include_router(face_profiles_router, prefix=settings.API_V1_STR)
app.include_router(attendance_router, prefix=settings.API_V1_STR)
app.include_router(dashboard_router, prefix=settings.API_V1_STR)
app.include_router(settings_router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "model": settings.FACE_MODEL_NAME,
        "timezone": settings.TIMEZONE,
    }


@app.get("/", tags=["System"])
def root():
    return {
        "message": "Welcome to FaceAttend API",
        "docs": "/docs",
        "health": "/health",
    }
