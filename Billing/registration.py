import os
import requests
from .logger import logger

# Allow overriding registry and service URL from environment
REGISTRY_URL = os.getenv("REGISTRY_URL", "")
SERVICE_URL = os.getenv("SERVICE_URL", "http://localhost:8001/health")

SERVICE_DATA = {
    "id": os.getenv("SERVICE_ID", "billing-1"),
    "kind": "billing",
    "url": SERVICE_URL,
    "status": "UP"
}

def register_service():
    """Optionally register with service discovery if REGISTRY_URL is set."""
    if not REGISTRY_URL:
        logger.info("Service discovery disabled (REGISTRY_URL not set)")
        return
    try:
        logger.info(f"Attempting to register with Service Discovery at {REGISTRY_URL}")
        res = requests.post(
            REGISTRY_URL,
            json=SERVICE_DATA,
            headers={"content-type": "application/json"}
        )
        res.raise_for_status()
        logger.info("Successfully registered with Service Discovery.")
    except requests.exceptions.RequestException as e:
        logger.error(f"Could not register with Service Discovery: {e}")