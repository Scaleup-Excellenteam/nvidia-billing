import requests
from Billing.logger import logger

# URL of the Service Discovery registry
# In a real app, get this from an environment variable
REGISTRY_URL = "http://localhost:7000/registry/parts"

# Details of our service
SERVICE_DATA = {
    "id": "billing-1",
    "kind": "billing",
    "url": "http://localhost:8001/health", # Use the correct port for this service
    "status": "UP"
}

def register_service():
    """Sends a request to the Service Discovery to register this service."""
    try:
        logger.info(f"Attempting to register with Service Discovery at {REGISTRY_URL}")
        res = requests.post(
            REGISTRY_URL,
            json=SERVICE_DATA,
            headers={"content-type": "application/json"}
        )
        res.raise_for_status()  # Raises an exception for bad status codes (4xx or 5xx)
        logger.info("Successfully registered with Service Discovery.")
    except requests.exceptions.RequestException as e:
        logger.error(f"Could not register with Service Discovery: {e}")