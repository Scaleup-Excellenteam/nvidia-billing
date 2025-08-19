# Billing/core/billing.py
from typing import List
import numpy as np
from . import schemas

# Fixed order of metrics to ensure consistency
ORDER = ["base_container_fee", "cpu_usage", "memory_usage", "storage", "network"]

# Centralized rate configuration (dollars per unit)
RATES = {
    "base_container_fee": 0.01,  # $ per container/hour
    "cpu_usage": 0.02,       # $ per vCPU/hour
    "memory_usage": 0.01,    # $ per GB/hour
    "storage": 0.10,         # $ per GB/month
    "network": 0.05,         # $ per GB outbound
}

def get_quantities_from_record(usage: schemas.ImageUsageRecord) -> list:
    """Helper function to extract billing quantities from a usage record."""
    # Assumption: Each usage record represents usage over ONE hour.
    total_vcpu_hours = sum(c.vcpu_hours for c in usage.containers)
    total_memory_gb_hours = sum(c.memory_gb_hours for c in usage.containers)
    num_containers = len(usage.containers)

    return [
        num_containers,
        total_vcpu_hours,
        total_memory_gb_hours,
        usage.storage_gb_month,
        usage.network_gb,
    ]

def calc_batch(usages: list[schemas.ImageUsageRecord], rates: dict = RATES) -> np.ndarray:
    """Returns a 2D NumPy array (matrix) of per-metric charges."""
    if not usages:
        return np.zeros((0, len(ORDER)), dtype=np.float64)

    qty = np.array([get_quantities_from_record(u) for u in usages], dtype=np.float64)
    price = np.array([rates[k] for k in ORDER], dtype=np.float64)
    mat = qty * price
    return mat


def calculate_total_costs(image_records: List[schemas.ImageUsageRecord]) -> dict:
    """
    Calculates costs based on a list of Pydantic usage records.
    Returns a dictionary of costs per metric.
    """
    if not image_records:
        return {key: 0 for key in ORDER}

    cost_matrix = calc_batch(image_records)
    total_costs_per_metric = np.sum(cost_matrix, axis=0)
    return dict(zip(ORDER, total_costs_per_metric))