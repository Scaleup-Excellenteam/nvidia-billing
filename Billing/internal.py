from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from Billing.core import schemas, crud
from Billing.core.database import get_db
from Billing.logger import logger

router = APIRouter()


@router.post("/usage", status_code=201)
def record_orchestrator_usage(stats: schemas.OrchestratorStats, db: Session = Depends(get_db)):
    """
    Receives raw stats from the Orchestrator, transforms them into the
    billing schema, and saves them to the database.
    """
    logger.info(f"Received usage data for container {stats.container_id}")

    # --- Transformation Logic ---
    # This logic converts the raw stats into the billable units your system uses.
    # Assumption: These stats represent the average usage over ONE hour.

    # Convert CPU percentage to vCPU-hours (100% CPU for 1 hour = 1 vCPU-hour)
    vcpu_hours_calculated = stats.cpu_percent / 100.0

    # Convert Memory MB for 1 hour into GB-hours
    memory_gb_hours_calculated = stats.mem_usage_mb / 1024.0

    # --- Prepare Data for Database ---

    # Create the Pydantic model that your CRUD function expects
    usage_record_to_save = schemas.ImageUsageRecord(
        customer_id=stats.customer_id,
        image_id=stats.image_id,
        timestamp=datetime.now(),
        containers=[
            schemas.ContainerUsage(
                container_id=stats.container_id,
                vcpu_hours=vcpu_hours_calculated,
                memory_gb_hours=memory_gb_hours_calculated
            )
        ],
        storage_gb_month=0,  # This would be updated by a different process
        network_gb=0  # This would be updated by the Load Balancer
    )

    # --- Save to Database ---
    crud.create_usage_record(db=db, record=usage_record_to_save)

    return {"status": "usage recorded and saved to database"}