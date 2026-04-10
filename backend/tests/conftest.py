# backend/tests/conftest.py
"""
Pytest configuration and fixtures for Huddle API tests.

Environment variables are set HERE, before any application module is
imported, so server.py reads the correct test values at module load time.
This file is always executed first by pytest — do not move env setup
into individual test files or helper modules that get imported earlier.
"""
import pytest
import asyncio
from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient
from faker import Faker
import os

# ── FIX #4: Set ALL required env vars before importing anything from the app.
# server.py reads os.environ at module load (not lazily), so these must be
# in place before the very first `from server import ...` line executes.
os.environ.setdefault("ENV", "test")
os.environ.setdefault("MONGO_URL", os.environ.get("TEST_MONGO_URL", "mongodb://localhost:27017"))
os.environ.setdefault("DB_NAME", "huddle_test")
os.environ.setdefault("JWT_SECRET", "test-secret-key-not-for-production")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ.setdefault("RATE_LIMIT_ENABLED", "true")

# Now it is safe to import the application.
from server import app, db as app_db, create_token, hash_password  # noqa: E402

fake = Faker()


# ── Event loop ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop():
    """Create a single event loop shared across the entire test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# ── Database ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
async def db():
    """
    Provide a clean database for each test.

    Wipes every collection before the test runs and again after, so
    tests are fully isolated regardless of execution order.
    """
    test_db = app_db

    # Pre-test cleanup
    collections = await test_db.list_collection_names()
    for collection in collections:
        await test_db[collection].delete_many({})

    yield test_db

    # Post-test cleanup
    collections = await test_db.list_collection_names()
    for collection in collections:
        await test_db[collection].delete_many({})


# ── HTTP clients ──────────────────────────────────────────────────────────────

@pytest.fixture
async def client(db):
    """Unauthenticated HTTP client wired directly to the FastAPI app."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_client(client: AsyncClient, test_user):
    """Authenticated HTTP client — token obtained via login."""
    login_response = await client.post("/api/auth/login", json={
        "email": test_user["email"],
        "password": test_user["password"],
    })
    assert login_response.status_code == 200, (
        f"auth_client fixture: login failed — {login_response.text}"
    )
    token = login_response.json()["access_token"]

    async with AsyncClient(
        app=app,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac


@pytest.fixture
async def other_auth_client(client: AsyncClient, other_test_user):
    """Authenticated HTTP client for the second test user."""
    login_response = await client.post("/api/auth/login", json={
        "email": other_test_user["email"],
        "password": other_test_user["password"],
    })
    assert login_response.status_code == 200, (
        f"other_auth_client fixture: login failed — {login_response.text}"
    )
    token = login_response.json()["access_token"]

    async with AsyncClient(
        app=app,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac


# ── User fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture
async def test_user(db):
    """
    Create a primary test user directly in the DB and return its credentials.

    The plain-text password is included in the returned dict so login
    tests can authenticate without knowing implementation details.
    """
    user_data = {
        "id": fake.uuid4(),
        "name": fake.name(),
        "email": fake.email(),
        "password": "TestPassword123!",
        "organization": fake.company(),
        "is_pro": False,
        "wo_count": 0,
        "time_saved_minutes": 0.0,
        "created_at": fake.iso8601(),
    }

    user_doc = {
        **user_data,
        "password_hash": hash_password(user_data["password"]),
    }
    del user_doc["password"]  # never store plain text

    await db.users.insert_one(user_doc)

    return {**user_data}  # plain password included for test use only


@pytest.fixture
async def other_test_user(db):
    """Create a second test user for multi-user isolation tests."""
    user_data = {
        "id": fake.uuid4(),
        "name": fake.name(),
        "email": fake.email(),
        "password": "OtherPassword123!",
        "organization": fake.company(),
        "is_pro": False,
        "wo_count": 0,
        "time_saved_minutes": 0.0,
        "created_at": fake.iso8601(),
    }

    user_doc = {
        **user_data,
        "password_hash": hash_password(user_data["password"]),
    }
    del user_doc["password"]

    await db.users.insert_one(user_doc)

    return {**user_data}


# ── Work-order fixtures ───────────────────────────────────────────────────────

@pytest.fixture
async def sample_work_order(auth_client: AsyncClient):
    """Create a single sample work order via the API and return the response body."""
    wo_data = {
        "wo_id": f"WO-SAMPLE-{fake.bothify('####')}",
        "serial_number": fake.bothify("SN-??????-####"),
        "asset_id": f"ASSET-{fake.bothify('####')}",
        "model": "UltraSound-Pro-3000",
        "manufacturer": "MedTech Corp",
        "location": fake.city(),
        "problem_description": "Power supply failure",
        "work_performed": "Replaced PSU and tested",
        "parts_used": ["PSU-12V-5A"],
        "risk_level": "Low",
        "compliance": {
            "electrical_safety": True,
            "performance_verification": True,
            "calibration": False,
            "visual_inspection": True,
            "parts_traceability": True,
            "risk_assessment": True,
            "documentation": True,
        },
        "status": "draft",
    }

    response = await auth_client.post("/api/workorders", json=wo_data)
    assert response.status_code == 200, f"sample_work_order fixture failed: {response.text}"
    return response.json()


@pytest.fixture
async def completed_work_orders(auth_client: AsyncClient):
    """Create five work orders (3 completed, 2 draft) for stats/reporting tests."""
    work_orders = []

    for i in range(5):
        wo_data = {
            "wo_id": f"WO-COMPLETE-{i}",
            "serial_number": f"SN-{fake.bothify('######')}",
            "work_performed": fake.sentence(),
            "status": "completed" if i < 3 else "draft",
            "compliance": {
                "electrical_safety": True,
                "performance_verification": True,
                "calibration": i < 2,
                "visual_inspection": True,
                "parts_traceability": True,
                "risk_assessment": True,
                "documentation": True,
            },
        }
        response = await auth_client.post("/api/workorders", json=wo_data)
        assert response.status_code == 200, f"completed_work_orders fixture failed on item {i}: {response.text}"
        work_orders.append(response.json())

    return work_orders


# ── Misc fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture
def jwt_secret():
    """Expose the JWT secret so token-structure tests can decode tokens."""
    return os.environ["JWT_SECRET"]
