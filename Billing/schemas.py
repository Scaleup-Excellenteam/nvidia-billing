# schemas.py

import enum
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# --- Enums ---

class PlanType(str, enum.Enum):
    """Defines the available customer subscription plans."""
    FREE = "Free"
    PRO = "Pro"
    ENTERPRISE = "Enterprise"

# --- Core Data Models ---

class Customer(BaseModel):
    """Represents a customer, also known as a 'Site Owner'[cite: 299]."""
    customer_id: str
    company_name: str
    plan_type: PlanType = PlanType.PRO

class ContainerUsage(BaseModel):
    """Represents the resource usage of a single container."""
    container_id: str
    cpu_usage_vcpu_hours: float
    memory_usage_gb_hours: float

class ImageUsageRecord(BaseModel):
    """Internal model for storing usage data received from the Orchestrator[cite: 305]."""
    customer_id: str
    image_id: str
    timestamp: datetime = datetime.now()
    containers: List[ContainerUsage]
    storage_gb: float
    network_gb_outbound: float

# --- API Response Models ---

class CostBreakdown(BaseModel):
    """Detailed cost breakdown per resource type based on the rate card[cite: 304]."""
    base_container_fee: float
    cpu: float
    memory: float
    storage: float
    network: float

class ImageCostResponse(BaseModel):
    """Response for displaying the cost of a single image[cite: 126]."""
    total_cost: float
    cost_breakdown: CostBreakdown
    last_updated: datetime

class CustomerSummaryResponse(BaseModel):
    """Response for the user's main summary screen."""
    total_cost: float
    total_containers: int
    images_count: int
    billing_period_start: datetime
    last_updated: datetime

class PaymentLimitResponse(BaseModel):
    """Response for getting an image's payment limit status[cite: 113]."""
    image_id: str
    current_cost: float
    limit: float
    limit_reached: bool

class SetPaymentLimitRequest(BaseModel):
    """Request body for setting a new payment limit."""
    limit: float

class SuccessResponse(BaseModel):
    """Generic success response for PUT/POST operations."""
    success: bool

# [cite_start]--- BI Schemas [cite: 132, 307] ---

class HistoricalDataPoint(BaseModel):
    """A single data point for a time-series chart."""
    date: str
    value: float

class RevenueBIResponse(BaseModel):
    """Response for the BI Revenue screen."""
    total_revenue: float
    monthly_growth_percent: float
    historical_data: List[HistoricalDataPoint]

class UsageBIResponse(BaseModel):
    """Response for the BI Usage screen."""
    total_customers: int
    active_images: int
    total_containers: int