import pytest
from datetime import datetime
import numpy as np

# Import the functions and schemas to be tested
from Billing.core.billing import calc_batch, RATES
from Billing.core import schemas


def test_calc_batch_with_single_record():
    """
    Tests the calculation for a single usage record with one container.
    """
    usage_record = schemas.ImageUsageRecord(
        customer_id="cust-1", image_id="img-1",
        containers=[schemas.ContainerUsage(container_id="c-1", vcpu_hours=10, memory_gb_hours=20)],
        storage_gb_month=5, network_gb=2
    )

    result = calc_batch([usage_record])

    # Expected costs:
    # base_fee: 1 * 0.01 = 0.01
    # cpu:     10 * 0.02 = 0.20
    # memory:  20 * 0.01 = 0.20
    # storage:  5 * 0.10 = 0.50
    # network:  2 * 0.05 = 0.10
    # Total = 1.01

    assert result.shape == (1, 5)
    assert np.isclose(result.sum(), 1.01)


def test_calc_batch_with_multiple_containers():
    """
    Tests that usage from multiple containers within a single record is summed correctly.
    """
    usage_record = schemas.ImageUsageRecord(
        customer_id="cust-1", image_id="img-1",
        containers=[
            schemas.ContainerUsage(container_id="c-1", vcpu_hours=10, memory_gb_hours=5),
            schemas.ContainerUsage(container_id="c-2", vcpu_hours=10, memory_gb_hours=5)
        ],
        storage_gb_month=0, network_gb=0
    )

    result = calc_batch([usage_record])

    # Expected costs:
    # base_fee: 2 * 0.01 = 0.02
    # cpu:     20 * 0.02 = 0.40
    # memory:  10 * 0.01 = 0.10
    # Total = 0.52

    assert np.isclose(result.sum(), 0.52)


def test_calc_batch_with_empty_list():
    """
    Tests that the function handles an empty list of usage records gracefully.
    """
    result = calc_batch([])
    assert result.shape == (0, 5)
    assert result.sum() == 0