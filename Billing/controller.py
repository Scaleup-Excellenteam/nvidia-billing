# controller.py

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
from .core.billing import calculate_total_costs

from .core import schemas, models, crud
from .core.database import engine, get_db
from .core.billing import calc_batch, ORDER  # UPDATED IMPORT
from .logger import (logger)
from .registration import register_service
from  . import internal # Import the new router

import numpy as np

models.Base.metadata.create_all(bind=engine)

app = FastAPI()

# --- Include Routers ---
app.include_router(
    internal.router,
    prefix="/internal", # All routes in this file will start with /internal
    tags=["Internal API"]
)



@app.on_event("startup")
async def startup_event():
    register_service()


@app.get("/health", tags=["Health"])
def health():
    return {"status": "OK", "service": "Billing"}


# Helper function now uses the imported calculation logic
def _calculate_costs_for_image(image_records: List[schemas.ImageUsageRecord]) -> dict:
    if not image_records:
        return {key: 0 for key in ORDER}
    cost_matrix = calc_batch(image_records)
    total_costs_per_metric = np.sum(cost_matrix, axis=0)
    return dict(zip(ORDER, total_costs_per_metric))


# --- Internal & Customer Management Endpoints ---

@app.post("/internal/usage", status_code=201, tags=["Internal"])
def record_usage(record: schemas.ImageUsageRecord, db: Session = Depends(get_db)):
    logger.info(" : /internal/usage")
    crud.create_usage_record(db=db, record=record)
    return {"status": "usage recorded"}


@app.post("/customers", response_model=schemas.Customer, status_code=201, tags=["Customers"])
def create_customer(customer: schemas.Customer, db: Session = Depends(get_db)):
    db_customer = crud.get_customer_by_id(db, customer.customer_id)
    if db_customer:
        raise HTTPException(status_code=400, detail="Customer with this ID already exists.")
    return crud.create_customer(db=db, customer=customer)


# --- UI Facing Endpoints ---

@app.get("/images/{image_id}/costs", response_model=schemas.ImageCostResponse, tags=["Images"])
def get_image_costs(image_id: str, db: Session = Depends(get_db)):
    logger.info(f"billing : /images/{image_id}/costs")
    db_records = crud.get_usage_for_image(db, image_id)
    pydantic_records = [schemas.ImageUsageRecord.model_validate(rec, from_attributes=True) for rec in db_records]
    calculated_costs = _calculate_costs_for_image(pydantic_records)

    breakdown = schemas.CostBreakdown(
        cpu=calculated_costs.get("cpu_usage", 0),
        memory=calculated_costs.get("memory_usage", 0),
        storage=calculated_costs.get("storage", 0),
        requests=0.0
    )
    total_cost = sum(calculated_costs.values())

    latest_container_count = 0
    if pydantic_records:
        latest_container_count = len(pydantic_records[-1].containers)

    return schemas.ImageCostResponse(
        total_cost=round(total_cost, 2),
        cost_breakdown=breakdown,
        containers_count=latest_container_count,
        total_requests=5000,
        last_updated=datetime.now()
    )


@app.get("/users/{user_id}/summary", response_model=schemas.UserSummaryResponse, tags=["Users"])
def get_user_summary(user_id: str, db: Session = Depends(get_db)):
    logger.info(f"billing : /users/{user_id}/summary")
    db_records = crud.get_usage_for_customer(db, user_id)
    pydantic_records = [schemas.ImageUsageRecord.model_validate(rec, from_attributes=True) for rec in db_records]

    images_in_summary = {rec.image_id for rec in pydantic_records}
    total_containers = sum(len(rec.containers) for rec in pydantic_records)

    calculated_costs = _calculate_costs_for_image(pydantic_records)
    customer_total_cost = sum(calculated_costs.values())

    start_date = datetime.now().replace(day=1)

    return schemas.UserSummaryResponse(
        total_cost=round(customer_total_cost, 2),
        total_containers=total_containers,
        images_count=len(images_in_summary),
        total_requests=150230,
        billing_period=f"{start_date.strftime('%B %d')} - {datetime.now().strftime('%B %d, %Y')}",
        last_updated=datetime.now()
    )


@app.get("/payment-limits/{image_id}", response_model=schemas.PaymentLimitResponse, tags=["Payment Limits"])
def get_payment_limit(image_id: str, db: Session = Depends(get_db)):
    logger.info(f"billing : /payment-limits/{image_id}")
    db_limit = crud.get_payment_limit(db, image_id)
    limit = db_limit.limit_amount if db_limit else 0.0

    db_records = crud.get_usage_for_image(db, image_id)
    pydantic_records = [schemas.ImageUsageRecord.model_validate(rec, from_attributes=True) for rec in db_records]
    calculated_costs = _calculate_costs_for_image(pydantic_records)
    current_cost = sum(calculated_costs.values())

    return schemas.PaymentLimitResponse(
        image_id=image_id,
        current_cost=round(current_cost, 2),
        limit=limit,
        limit_reached=(current_cost >= limit),
        remaining=round(max(0, limit - current_cost), 2)
    )


@app.put("/payment-limits/{image_id}", response_model=schemas.SuccessResponse, tags=["Payment Limits"])
def set_payment_limit(image_id: str, body: schemas.SetPaymentLimitRequest, db: Session = Depends(get_db)):
    logger.info(f"billing : PUT /payment-limits/{image_id}")
    crud.set_payment_limit(db, image_id, body.limit)
    return schemas.SuccessResponse(success=True)


@app.get("/bi/revenue", response_model=schemas.RevenueBIResponse, tags=["Business Intelligence"])
def get_bi_revenue(db: Session = Depends(get_db)):
    logger.info("billing : /bi/revenue")
    all_records = crud.get_all_usage(db)
    pydantic_records = [schemas.ImageUsageRecord.model_validate(rec, from_attributes=True) for rec in all_records]
    calculated_costs = _calculate_costs_for_image(pydantic_records)
    total_revenue = sum(calculated_costs.values())

    return schemas.RevenueBIResponse(
        total_revenue=round(total_revenue, 2),
        monthly_growth=15.5,
        historical_data=[]
    )


@app.get("/bi/usage", response_model=schemas.UsageBIResponse, tags=["Business Intelligence"])
def get_bi_usage(db: Session = Depends(get_db)):
    logger.info("billing : /bi/usage")
    return schemas.UsageBIResponse(
        total_customers=crud.get_customer_count(db),
        active_images=crud.get_active_image_count(db),
        total_containers=crud.get_total_container_count(db),
        average_load=0.65
    )


@app.get("/{user_id}/summary", response_model=schemas.UserSummaryResponse)
def get_user_summary(user_id: str, db: Session = Depends(get_db)):
    logger.info(f"billing : /users/{user_id}/summary")

    # 1. Fetch all usage records for this user from the DB
    db_records = crud.get_usage_for_customer(db, user_id)
    pydantic_records = [schemas.ImageUsageRecord.model_validate(rec, from_attributes=True) for rec in db_records]

    # 2. Calculate total cost using the helper function
    calculated_costs = calculate_total_costs(pydantic_records)
    customer_total_cost = sum(calculated_costs.values())

    # 3. Calculate other summary stats
    images_in_summary = {rec.image_id for rec in pydantic_records}

    # A simple way to get a container count for the summary
    total_containers = sum(len(rec.containers) for rec in pydantic_records)

    # 4. Format the billing period string
    start_date = datetime.now().replace(day=1)  # Start of the current month
    billing_period_str = f"{start_date.strftime('%B %d')} - {datetime.now().strftime('%B %d, %Y')}"

    return schemas.UserSummaryResponse(
        total_cost=round(customer_total_cost, 2),
        total_containers=total_containers,
        images_count=len(images_in_summary),
        total_requests=150230,  # This remains mocked for now
        billing_period=billing_period_str,
        last_updated=datetime.now()
    )