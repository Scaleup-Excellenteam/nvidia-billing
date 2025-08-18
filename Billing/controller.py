from fastapi import FastAPI, HTTPException
from datetime import datetime, timedelta
import schemas # Import the schemas from schemas.py
from logger import logger

app = FastAPI()

# --- Mock In-Memory Databases (to be replaced with real DB) ---
usage_db = {} # Stores ImageUsageRecord
customer_db = {} # Stores Customer
limit_db = {} # Stores payment limits per image

# --- Internal Endpoint (for Orchestrator to post data) ---

@app.post("/internal/usage")
def record_usage(record: schemas.ImageUsageRecord):
    """
    Internal endpoint for the Orchestrator to send usage data.
    """
    logger.info("billing : /internal/usage")
    if record.image_id not in usage_db:
        usage_db[record.image_id] = []
    usage_db[record.image_id].append(record)
    return {"status": "usage recorded"}

# --- UI Facing Endpoints ---

@app.get("/images/{image_id}/costs", response_model=schemas.ImageCostResponse)
def get_image_costs(image_id: str):
    """
    Provides the total cost and breakdown for a single image.
    """
    logger.info("billing : /images/{image_id}/costs")
    breakdown = schemas.CostBreakdown(
        base_container_fee=21.60, # 3 containers * 24h * 30d * $0.01
        cpu=86.40,
        memory=43.20,
        storage=1.00,
        network=5.00
    )
    # CORRECTED: .dict() is deprecated; use .model_dump() instead.
    total = sum(breakdown.model_dump().values())
    return schemas.ImageCostResponse(
        total_cost=total,
        cost_breakdown=breakdown,
        last_updated=datetime.now()
    )

@app.get("/customers/{customer_id}/summary", response_model=schemas.CustomerSummaryResponse)
def get_customer_summary(customer_id: str):
    """
    Provides a billing and usage summary for a customer.
    """
    logger.info("billing : /images/{image_id}/costs")
    # CORRECTED: The field name in the schema is 'billing_period_start'.
    return schemas.CustomerSummaryResponse(
        total_cost=1250.75,
        total_containers=15,
        images_count=4,
        billing_period_start=datetime.now() - timedelta(days=18),
        last_updated=datetime.now()
    )

@app.get("/payment-limits/{image_id}", response_model=schemas.PaymentLimitResponse)
def get_payment_limit(image_id: str):
    """
    Gets the current payment limit status for an image.
    """
    logger.info("billing : /payment-limits/{image_id}")
    limit = limit_db.get(image_id, 0.0)
    current_cost = 85.50
    # CORRECTED: Ensure 'remaining' is never negative.
    remaining_cost = max(0, limit - current_cost)
    return schemas.PaymentLimitResponse(
        image_id=image_id,
        current_cost=current_cost,
        limit=limit,
        limit_reached=(current_cost >= limit),
        remaining=remaining_cost
    )

@app.put("/payment-limits/{image_id}", response_model=schemas.SuccessResponse)
def set_payment_limit(image_id: str, body: schemas.SetPaymentLimitRequest):
    """
    Sets or updates the payment limit for an image.
    """
    logger.info("billing : /payment-limits/{image_id}")

    if body.limit < 0:
        raise HTTPException(status_code=400, detail="Limit cannot be negative.")
    limit_db[image_id] = body.limit
    return schemas.SuccessResponse(success=True)

# --- BI Endpoints ---

@app.get("/bi/revenue", response_model=schemas.RevenueBIResponse)
def get_bi_revenue():
    """
    Provides high-level revenue metrics for the management BI dashboard.
    """
    logger.info("billing : /bi/revenue")
    # CORRECTED: The field name in the schema is 'monthly_growth_percent'.
    return schemas.RevenueBIResponse(
        total_revenue=250_000.00,
        monthly_growth_percent=15.5,
        historical_data=[
            schemas.HistoricalDataPoint(date="2025-06-01", value=205000),
            schemas.HistoricalDataPoint(date="2025-07-01", value=225000),
            schemas.HistoricalDataPoint(date="2025-08-01", value=250000),
        ]
    )

@app.get("/bi/usage", response_model=schemas.UsageBIResponse)
def get_bi_usage():
    """
    Provides high-level usage metrics for the management BI dashboard.
    """
    logger.info("billing : /bi/usage")
    # CORRECTED: Changed 'average_load' to a more logical float value (99% -> 0.99).
    return schemas.UsageBIResponse(
        total_customers=120,
        active_images=540,
        total_containers=1620,
        average_load=0.99
    )