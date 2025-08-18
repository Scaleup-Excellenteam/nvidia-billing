# calculation_logic.py
from datetime import datetime
import numpy as np
from Billing.core import schemas

# Fixed order of metrics to ensure consistency
ORDER = ["base_container_fee", "cpu_usage", "memory_usage", "storage", "network"]

# Centralized rate configuration (dollars per unit)
# [cite_start]Rates are based on the provided project definition[cite: 304].
RATES = {
    "base_container_fee": 0.01,  # $ per container/hour
    "cpu_usage": 0.02,  # $ per vCPU/hour
    "memory_usage": 0.01,  # $ per GB/hour
    "storage": 0.10,  # $ per GB/month
    "network": 0.05  # $ per GB outbound
}


def get_quantities_from_record(usage: schemas.ImageUsageRecord) -> list:
    """Helper function to extract billing quantities from a usage record."""
    # Assumption: Each usage record represents usage over ONE hour.

    # Correctly sum CPU and Memory from all containers within the image
    total_vcpu_hours = sum(c.vcpu_hours for c in usage.containers)
    total_memory_gb_hours = sum(c.memory_gb_hours for c in usage.containers)

    # The quantity for the base fee is the number of containers for that hour
    num_containers = len(usage.containers)

    return [
        num_containers,
        total_vcpu_hours,
        total_memory_gb_hours,
        usage.storage_gb_month,
        usage.network_gb,
    ]


def calc_array(usage: schemas.ImageUsageRecord, rates: dict = RATES) -> np.ndarray:
    """Returns a 1D NumPy array of per-metric charges."""
    # CORRECTED: Build quantity vector using the helper function to match the schema
    qty = np.array(get_quantities_from_record(usage), dtype=np.float64)
    price = np.array([rates[k] for k in ORDER], dtype=np.float64)
    arr = qty * price
    return arr


def calc_batch(usages: list[schemas.ImageUsageRecord], rates: dict = RATES) -> np.ndarray:
    """Returns a 2D NumPy array (matrix) of per-metric charges."""
    if not usages:
        return np.zeros((0, len(ORDER)), dtype=np.float64)

    # CORRECTED: Build the quantity matrix by iterating through records
    qty = np.array([get_quantities_from_record(u) for u in usages], dtype=np.float64)
    price = np.array([rates[k] for k in ORDER], dtype=np.float64)
    mat = qty * price
    return mat


# Example quick test
if __name__ == "__main__":
    # CORRECTED: Instantiation of usage records with valid syntax and data types.
    # Example 1: An image with one container
    u1 = schemas.ImageUsageRecord(
        customer_id="cust-123",
        image_id="img-abc",
        containers=[
            schemas.ContainerUsage(container_id="cont-1", vcpu_hours=20, memory_gb_hours=40)
        ],
        storage_gb_month=5,
        network_gb=2,
    )

    # Example 2: A more complex image with two containers
    u2 = schemas.ImageUsageRecord(
        customer_id="cust-456",
        image_id="img-xyz",
        containers=[
            schemas.ContainerUsage(container_id="cont-2a", vcpu_hours=30, memory_gb_hours=15),
            schemas.ContainerUsage(container_id="cont-2b", vcpu_hours=30, memory_gb_hours=15),
        ],
        storage_gb_month=10,
        network_gb=100,
    )

    arr1 = calc_array(u1)
    arr2 = calc_array(u2)
    batch = calc_batch([u1, u2])

    print("Per-metric charges (u1):", arr1, "\nTotal:", arr1.sum(), "\n")
    print("Per-metric charges (u2):", arr2, "\nTotal:", arr2.sum(), "\n")
    print("Batch matrix:\n", batch, "\n")
    print("Totals per record in batch:", batch.sum(axis=1))