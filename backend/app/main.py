import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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
from app.api.v1.settings import router as settings_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("faceattend")


def init_db(db: Session) -> None:
    """Creates database tables and seeds initial administrator and settings."""
    Base.metadata.create_all(bind=engine)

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
        logger.info("Administrator seeded successfully.")

    # Seed initial system settings if absent
    initial_settings = [
        ("recognition_threshold", str(settings.RECOGNITION_THRESHOLD), "Face matching cosine distance threshold"),
        ("default_session_code", settings.DEFAULT_SESSION_CODE, "Default attendance session code"),
        ("enable_anti_spoofing", str(settings.ENABLE_ANTI_SPOOFING).lower(), "Enable passive anti-spoofing blur check"),
        ("anti_spoofing_blur_threshold", str(settings.ANTI_SPOOFING_BLUR_THRESHOLD), "Minimum Laplacian blur threshold"),
    ]
    for key, val, desc in initial_settings:
        item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if not item:
            db.add(SystemSetting(key=key, value=val, description=desc))
    db.commit()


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
