# controller.py

from fastapi import FastAPI, HTTPException
from datetime import datetime, timedelta
from Billing.core import schemas
from Billing.core.biling import calc_batch, ORDER
from Billing.logger import logger
from Billing.core.registration import register_service
import numpy as np

app = FastAPI()

# --- Startup Event ---
@app.on_event("startup")
async def startup_event():
    """This function will be run automatically when the application starts."""
    register_service()

# --- Mock In-Memory Databases ---
# ... (your databases: usage_db, customer_db, limit_db)

# --- Health Endpoint ---
@app.get("/health")
def health():
    """A simple endpoint to confirm the service is running."""
    return {"status": "OK", "service": "Billing"}

# --- Mock In-Memory Databases (to be replaced with real DB) ---
usage_db = {}  # Stores ImageUsageRecord
customer_db = {}  # Stores Customer
limit_db = {}  # Stores payment limits per image


# --- Helper Function for Cost Calculation ---

def _calculate_costs_for_image(image_id: str) -> dict:
    """
    Calculates the total cost breakdown for a given image_id from the usage_db.
    Returns a dictionary of costs per metric.
    """
    image_records = usage_db.get(image_id, [])
    if not image_records:
        # Return a dictionary with zero values for all known metrics
        return {key: 0 for key in ORDER}

    # Use the business logic to get a matrix of costs
    cost_matrix = calc_batch(image_records)

    # Sum the costs for each metric across all records
    total_costs_per_metric = np.sum(cost_matrix, axis=0)

    # Create the breakdown using the ORDER constant to map values correctly
    return dict(zip(ORDER, total_costs_per_metric))


# --- Internal Endpoint (for Orchestrator to post data) ---

@app.post("/internal/usage")
def record_usage(record: schemas.ImageUsageRecord):
    logger.info(" : /internal/usage")
    if record.image_id not in usage_db:
        usage_db[record.image_id] = []
    usage_db[record.image_id].append(record)
    return {"status": "usage recorded"}


# --- UI Facing Endpoints ---

@app.get("/images/{image_id}/costs", response_model=schemas.ImageCostResponse)
def get_image_costs(image_id: str):
    logger.info(f"billing : /images/{image_id}/costs")

    calculated_costs = _calculate_costs_for_image(image_id)

    # Create the breakdown in the format required by the UI team
    breakdown = schemas.CostBreakdown(
        cpu=calculated_costs.get("cpu_usage", 0),
        memory=calculated_costs.get("memory_usage", 0),
        storage=calculated_costs.get("storage", 0),
        requests=0.0  # Mocked, as 'requests' is not in our calculation logic yet
    )

    # Total cost is the sum of all calculated metrics, not just the breakdown for the UI
    total_cost = sum(calculated_costs.values())

    # Get the latest container count for this image
    latest_container_count = 0
    if usage_db.get(image_id):
        latest_container_count = len(usage_db[image_id][-1].containers)

    return schemas.ImageCostResponse(
        total_cost=round(total_cost, 2),
        cost_breakdown=breakdown,
        containers_count=latest_container_count,
        total_requests=5000,  # Mock data for new field
        last_updated=datetime.now()
    )


@app.get("/users/{user_id}/summary", response_model=schemas.UserSummaryResponse)
def get_user_summary(user_id: str):
    logger.info(f"billing : /users/{user_id}/summary")

    customer_total_cost = 0
    customer_total_containers = 0

    # Find all images belonging to this customer
    customer_images = {rec.image_id for recs in usage_db.values() for rec in recs if rec.customer_id == user_id}

    for image_id in customer_images:
        calculated_costs = _calculate_costs_for_image(image_id)
        customer_total_cost += sum(calculated_costs.values())
        if usage_db.get(image_id):
            customer_total_containers += len(usage_db[image_id][-1].containers)

    start_date = datetime.now() - timedelta(days=datetime.now().day - 1)  # Start of the current month

    return schemas.UserSummaryResponse(
        total_cost=round(customer_total_cost, 2),
        total_containers=customer_total_containers,
        images_count=len(customer_images),
        total_requests=150230,  # Mock data for new field
        billing_period=f"{start_date.strftime('%B %d')} - {datetime.now().strftime('%B %d, %Y')}",
        last_updated=datetime.now()
    )


@app.get("/payment-limits/{image_id}", response_model=schemas.PaymentLimitResponse)
def get_payment_limit(image_id: str):
    logger.info(f"billing : /payment-limits/{image_id}")

    limit = limit_db.get(image_id, 0.0)
    calculated_costs = _calculate_costs_for_image(image_id)
    current_cost = sum(calculated_costs.values())

    return schemas.PaymentLimitResponse(
        image_id=image_id,
        current_cost=round(current_cost, 2),
        limit=limit,
        limit_reached=(current_cost >= limit),
        remaining=round(max(0, limit - current_cost), 2)
    )


@app.put("/payment-limits/{image_id}", response_model=schemas.SuccessResponse)
def set_payment_limit(image_id: str, body: schemas.SetPaymentLimitRequest):
    logger.info(f"billing : PUT /payment-limits/{image_id}")
    if body.limit < 0:
        raise HTTPException(status_code=400, detail="Limit cannot be negative.")
    limit_db[image_id] = body.limit
    return schemas.SuccessResponse(success=True)


# --- BI Endpoints ---

@app.get("/bi/revenue", response_model=schemas.RevenueBIResponse)
def get_bi_revenue():
    logger.info("billing : /bi/revenue")

    total_revenue = 0
    all_image_ids = usage_db.keys()
    for image_id in all_image_ids:
        calculated_costs = _calculate_costs_for_image(image_id)
        total_revenue += sum(calculated_costs.values())

    # Historical data and growth remain mocked as they require more complex logic
    return schemas.RevenueBIResponse(
        total_revenue=round(total_revenue, 2),
        monthly_growth=15.5,
        historical_data=[
            schemas.HistoricalRevenuePoint(date="2025-06-01", revenue=205000),
            schemas.HistoricalRevenuePoint(date="2025-07-01", revenue=225000),
            schemas.HistoricalRevenuePoint(date="2025-08-01", revenue=250000),
        ]
    )


@app.get("/bi/usage", response_model=schemas.UsageBIResponse)
def get_bi_usage():
    logger.info("billing : /bi/usage")

    total_customers = len(customer_db)
    active_images = len(usage_db)
    total_containers = sum(len(records[-1].containers) for records in usage_db.values() if records)

    return schemas.UsageBIResponse(
        total_customers=total_customers,
        active_images=active_images,
        total_containers=total_containers,
        average_load=0.65  # This remains mocked
    )