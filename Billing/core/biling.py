import numpy as np

# Fixed order of metrics to ensure consistency (e.g., DB column order, API contracts, reproducibility)
ORDER = ["base_container_fee", "cpu_usage", "memory_usage", "storage", "network"]

# Centralized rate configuration (dollars per unit)
RATES = {
    "base_container_fee": 0.01,   # $ per container/hour
    "cpu_usage": 0.02,            # $ per vCPU/hour
    "memory_usage": 0.01,         # $ per GB/hour
    "storage": 0.10,              # $ per GB/month
    "network": 0.05               # $ per GB outbound
}


class UsageRecord:
    """Represents raw usage metrics for a single container/session period."""

    def __init__(self, hours, vcpu_hours, memory_gb_hours, storage_gb_month=0.0, network_gb=0.0):
        self.hours = hours
        self.vcpu_hours = vcpu_hours
        self.memory_gb_hours = memory_gb_hours
        self.storage_gb_month = storage_gb_month
        self.network_gb = network_gb


def calc_array(usage: UsageRecord, rates: dict = RATES) -> np.ndarray:
    """
    Returns a 1D NumPy array of per-metric charges (float64).
    - Input: a UsageRecord instance
    - Output: vector [base, cpu, memory, storage, network]
    - No rounding: preserves exact floating-point multiplication results
    """
    # Build a quantity vector from usage
    qty = np.array([
        usage.hours,
        usage.vcpu_hours,
        usage.memory_gb_hours,
        usage.storage_gb_month,
        usage.network_gb,
    ], dtype=np.float64)

    # Price vector aligned with ORDER
    price = np.array([rates[k] for k in ORDER], dtype=np.float64)

    # Elementwise multiply → per-metric charges
    arr = qty * price

    return arr  # float64, no rounding


def calc_batch(usages: list[UsageRecord], rates: dict = RATES) -> np.ndarray:
    """
    Returns a 2D NumPy array shape (N_records, N_metrics) with per-metric charges.
    - Input: list of UsageRecord
    - Output: matrix with rows = records, cols = ORDER metrics
    - No rounding: preserves exact floating-point multiplication results
    """
    if not usages:
        return np.zeros((0, len(ORDER)), dtype=np.float64)

    # Build a 2D quantity matrix
    qty = np.array([
        [u.hours, u.vcpu_hours, u.memory_gb_hours, u.storage_gb_month, u.network_gb]
        for u in usages
    ], dtype=np.float64)

    # Broadcast multiply with price vector
    price = np.array([rates[k] for k in ORDER], dtype=np.float64)
    mat = qty * price

    return mat  # float64, no rounding


# Example quick test
if __name__ == "__main__":
    u1 = UsageRecord(hours=10, vcpu_hours=20, memory_gb_hours=40, storage_gb_month=5, network_gb=2)
    u2 = UsageRecord(hours=5, vcpu_hours=10, memory_gb_hours=15)

    arr1 = calc_array(u1)
    arr2 = calc_array(u2)
    batch = calc_batch([u1, u2])

    print("Per-metric charges (u1):", arr1, "Total:", arr1.sum())
    print("Per-metric charges (u2):", arr2, "Total:", arr2.sum())
    print("Batch matrix:\n", batch)
    print("Totals:", batch.sum(axis=1))

