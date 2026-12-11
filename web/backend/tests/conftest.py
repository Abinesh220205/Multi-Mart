import os
import tempfile

# Configure BEFORE the application is imported.
os.environ.update(
    DATABASE_URL="sqlite+pysqlite:///:memory:",
    SECRET_KEY="test-secret-key-test-secret-key-0123456789",
    REDIS_URL="",
    ENV="test",
    RATE_LIMIT_ENABLED="false",
    ENABLE_BACKGROUND_JOBS="false",
    AUTO_APPROVE_TENANTS="true",
    BCRYPT_ROUNDS="4",
    UPLOAD_DIR=tempfile.mkdtemp(prefix="uploads-"),
    SUPERADMIN_EMAIL="",
    RAZORPAY_KEY_ID="",
    RAZORPAY_KEY_SECRET="",
    RAZORPAY_MOCK="false",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.bootstrap import init_platform  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.kv import kv  # noqa: E402
from app.main import app  # noqa: E402
from tests.helpers import PASSWORD  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    kv.clear_memory()
    db = SessionLocal()
    try:
        init_platform(db)
    finally:
        db.close()
    yield


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture
def admin_headers(client):
    from app.core.database import SessionLocal as S
    from app.core.security import hash_password
    from app.core.tenant import unscoped
    from app.models import User

    db = S()
    with unscoped(db):
        db.add(User(email="admin@test.dev", password_hash=hash_password(PASSWORD), full_name="Admin", account_type="super_admin", email_verified=True))
        db.commit()
    db.close()
    r = client.post("/api/v1/auth/login", json={"email": "admin@test.dev", "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
