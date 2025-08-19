# Billing/core/models.py

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from .database import Base  # We will create this in the next step


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String, unique=True, index=True, nullable=False)
    company_name = Column(String)
    plan_type = Column(String)


class ImageUsageRecord(Base):
    __tablename__ = "image_usage_records"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String, index=True, nullable=False)
    image_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, nullable=False)
    storage_gb_month = Column(Float)
    network_gb = Column(Float)

    containers = relationship("ContainerUsage", back_populates="image_record", cascade="all, delete-orphan")


class ContainerUsage(Base):
    __tablename__ = "container_usage"
    id = Column(Integer, primary_key=True, index=True)
    image_record_id = Column(Integer, ForeignKey("image_usage_records.id"))
    container_id = Column(String)
    vcpu_hours = Column(Float)
    memory_gb_hours = Column(Float)

    image_record = relationship("ImageUsageRecord", back_populates="containers")


class PaymentLimit(Base):
    __tablename__ = "payment_limits"
    id = Column(Integer, primary_key=True, index=True)
    image_id = Column(String, unique=True, index=True, nullable=False)
    limit_amount = Column(Float, nullable=False)