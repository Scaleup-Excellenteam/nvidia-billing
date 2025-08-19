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
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"  # Use an in-memory SQLite database for tests
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create the tables in the test database
Base.metadata.create_all(bind=engine)


# --- Test Dependency Override ---
def override_get_db():
    """A dependency to override the production DB with the test DB."""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


# Apply the override to our app
app.dependency_overrides[get_db] = override_get_db

# Create the test client
client = TestClient(app)


# --- The Tests ---

def test_health_check():
    """Tests the /health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "OK", "service": "Billing"}


def test_record_usage_and_get_costs():
    """
    Tests the full flow:
    1. Post a usage record.
    2. Get the calculated cost for that record.
    """
    # Step 1: Post a usage record
    usage_data = {
        "customer_id": "cust-test-123",
        "image_id": "img-test-abc",
        "containers": [{"container_id": "c-test-1", "vcpu_hours": 100, "memory_gb_hours": 50}],
        "storage_gb_month": 10,
        "network_gb": 20
    }
    response_post = client.post("/internal/usage", json=usage_data)
    assert response_post.status_code == 201
    assert response_post.json() == {"status": "usage recorded"}

    # Step 2: Get the calculated cost for that image
    response_get = client.get("/images/img-test-abc/costs")
    assert response_get.status_code == 200

    data = response_get.json()

    # Expected costs:
    # base_fee: 1 * 0.01 = 0.01
    # cpu:    100 * 0.02 = 2.00
    # memory:  50 * 0.01 = 0.50
    # storage: 10 * 0.10 = 1.00
    # network: 20 * 0.05 = 1.00
    # Total = 4.51

    assert data["total_cost"] == 4.51
    assert data["cost_breakdown"]["cpu"] == 2.00


def test_get_costs_for_nonexistent_image():
    """Tests that getting costs for an image with no usage returns zero."""
    response = client.get("/images/nonexistent-image/costs")
    assert response.status_code == 200
    data = response.json()
    assert data["total_cost"] == 0