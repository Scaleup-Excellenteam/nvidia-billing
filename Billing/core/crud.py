# Billing/core/crud.py

from sqlalchemy.orm import Session
from sqlalchemy import func, distinct
from . import models, schemas

# CRUD for Usage Records
def get_usage_for_image(db: Session, image_id: str) -> list[models.ImageUsageRecord]:
    return db.query(models.ImageUsageRecord).filter(models.ImageUsageRecord.image_id == image_id).all()

def get_usage_for_customer(db: Session, customer_id: str) -> list[models.ImageUsageRecord]:
    return db.query(models.ImageUsageRecord).filter(models.ImageUsageRecord.customer_id == customer_id).all()

def get_all_usage(db: Session) -> list[models.ImageUsageRecord]:
    return db.query(models.ImageUsageRecord).all()

def create_usage_record(db: Session, record: schemas.ImageUsageRecord) -> models.ImageUsageRecord:
    db_usage_record = models.ImageUsageRecord(**record.model_dump(exclude={"containers"}))
    for container_data in record.containers:
        db_container = models.ContainerUsage(**container_data.model_dump(), image_record=db_usage_record)
        db.add(db_container)
    db.add(db_usage_record)
    db.commit()
    db.refresh(db_usage_record)
    return db_usage_record

# CRUD for Customers
def get_customer_by_id(db: Session, customer_id: str) -> models.Customer | None:
    return db.query(models.Customer).filter(models.Customer.customer_id == customer_id).first()

def create_customer(db: Session, customer: schemas.Customer) -> models.Customer:
    db_customer = models.Customer(**customer.model_dump())
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return db_customer

# CRUD for Payment Limits
def get_payment_limit(db: Session, image_id: str) -> models.PaymentLimit | None:
    return db.query(models.PaymentLimit).filter(models.PaymentLimit.image_id == image_id).first()

def set_payment_limit(db: Session, image_id: str, limit: float) -> models.PaymentLimit:
    db_limit = get_payment_limit(db, image_id)
    if db_limit:
        db_limit.limit_amount = limit
    else:
        db_limit = models.PaymentLimit(image_id=image_id, limit_amount=limit)
        db.add(db_limit)
    db.commit()
    db.refresh(db_limit)
    return db_limit

# CRUD for BI
def get_customer_count(db: Session) -> int:
    return db.query(func.count(models.Customer.id)).scalar()

def get_active_image_count(db: Session) -> int:
    return db.query(func.count(distinct(models.ImageUsageRecord.image_id))).scalar()

def get_total_container_count(db: Session) -> int:
    # This is a simplified count; a real implementation might be more complex
    return db.query(func.sum(models.ContainerUsage.id)).count()