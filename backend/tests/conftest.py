import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Add backend directory to sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.db.base import Base
from app.db.session import get_db
from app.main import app, init_db
from app.core.security import get_password_hash, create_access_token
from app.models.admin import Admin
from app.models.user import User
from app.models.face_profile import FaceProfile

# Use an in-memory SQLite database for deterministic, fast tests
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """Creates a fresh database schema for each test function."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()

    # Seed admin user
    admin = Admin(
        username="admin",
        organization_name="Default Org",
        password_hash=get_password_hash("admin123"),
    )
    session.add(admin)
    session.commit()
    session.refresh(admin)

    yield session

    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def default_admin(db_session):
    """Returns the seeded default admin."""
    return db_session.query(Admin).filter(Admin.username == "admin").first()


@pytest.fixture(scope="function")
def client(db_session):
    """Provides a TestClient with database dependency overridden to test DB."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_token_headers():
    """Generates an Authorization header with a valid JWT token for 'admin'."""
    token = create_access_token(subject="admin")
    return {"Authorization": f"Bearer {token}"}
