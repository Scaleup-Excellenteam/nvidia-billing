import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime

# Import your main app and other necessary components
from Billing.controller import app
from Billing.core.database import Base, get_db
from Billing.core import schemas

# --- Test Database Setup ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# --- Pytest Fixture for a Clean Database ---
@pytest.fixture()
def db_session():
    """
    This fixture creates a new, clean database for each test function.
    """
    Base.metadata.create_all(bind=engine)  # Create tables
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)  # Drop all tables after the test


# --- Test Dependency Override ---
def override_get_db():
    """A dependency to override the production DB with the test DB session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

# Create the test client
client = TestClient(app)


# --- The Tests ---

def test_health_check():
    """Tests the /health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "OK", "service": "Billing"}


def test_record_usage_and_get_costs(db_session):
    """
    Tests the full flow:
    1. Post a raw usage stat from the "Orchestrator".
    2. Get the calculated cost for the corresponding image.
    """
    # Step 1: Post a usage record SIMULATING the Orchestrator
    # This data now matches the OrchestratorStats schema
    orchestrator_data = {
        "customer_id": "cust-test-123",
        "image_id": "img-test-abc",
        "container_id": "c-test-1",
        "cpu_percent": 10.0,  # e.g., 10% CPU usage
        "mem_usage_mb": 2048  # e.g., 2048 MB of RAM
    }
    response_post = client.post("/internal/usage", json=orchestrator_data)

    # If the test fails again, this will show the new error
    if response_post.status_code != 201:
        print(response_post.json())

    assert response_post.status_code == 201
    assert response_post.json()["status"] == "usage recorded and saved to database"

    # Step 2: Get the calculated cost for that image
    response_get = client.get("/images/img-test-abc/costs")
    assert response_get.status_code == 200

    data = response_get.json()

    # Expected costs based on the transformation logic:
    # vcpu_hours = 10.0 / 100.0 = 0.1
    # memory_gb_hours = 2048 / 1024 = 2.0
    # base_fee: 1 container * $0.01 = 0.01
    # cpu:    0.1 vcpu_hr * $0.02 = 0.002
    # memory:  2.0 gb_hr * $0.01 = 0.02
    # storage/network are 0 in this record
    # Total = 0.01 + 0.002 + 0.02 = 0.032

    assert data["total_cost"] == 0.03  # Rounded to 2 decimal places


def test_get_costs_for_nonexistent_image(db_session):  # Use the clean DB fixture
    """Tests that getting costs for an image with no usage returns zero."""
    response = client.get("/images/nonexistent-image/costs")
    assert response.status_code == 200
    data = response.json()
    assert data["total_cost"] == 0


def test_payment_limit_flow(db_session):
    """
    Tests the full flow for setting and getting a payment limit.
    """
    image_id = "img-limit-test-123"
    limit_amount = 150.0

    # Step 1: Set a new payment limit
    response_put = client.put(
        f"/payment-limits/{image_id}",
        json={"limit": limit_amount}
    )
    assert response_put.status_code == 200
    assert response_put.json() == {"success": True}

    # Step 2: Get the payment limit and verify it was saved
    response_get = client.get(f"/payment-limits/{image_id}")
    assert response_get.status_code == 200

    data = response_get.json()
    assert data["image_id"] == image_id
    assert data["limit"] == limit_amount