# schemas.py

import enum
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# --- Enums (Unchanged) ---
class PlanType(str, enum.Enum):
    FREE = "Free"
    PRO = "Pro"
    ENTERPRISE = "Enterprise"

# --- Core Data Models (Internal, Unchanged) ---
class Customer(BaseModel):
    customer_id: str
    company_name: str
    plan_type: PlanType = PlanType.PRO

class ContainerUsage(BaseModel):
    container_id: str
    vcpu_hours: float
    memory_gb_hours: float

class ImageUsageRecord(BaseModel):
    customer_id: str
    image_id: str
    timestamp: datetime = datetime.now()
    containers: List[ContainerUsage]
    storage_gb_month: float
    network_gb: float

# --- API Request/Response Schemas (Updated for UI Team) ---

class CostBreakdown(BaseModel):
    """CHANGED: Aligned with the UI team's specification."""
    cpu: float
    memory: float
    storage: float
    requests: float # 'requests' is now a required field

class ImageCostResponse(BaseModel):
    """CHANGED: Added optional fields required by the UI team."""
    total_cost: float
    current_payment: Optional[float] = None
    cost_breakdown: CostBreakdown
    containers_count: Optional[int] = None
    total_requests: Optional[int] = None
    last_updated: datetime

class UserSummaryResponse(BaseModel):
    """CHANGED: Renamed fields and changed types to match the UI spec."""
    total_cost: float
    total_containers: int
    total_requests: int
    images_count: int
    billing_period: str # Changed from datetime to string
    last_updated: datetime

class PaymentLimitResponse(BaseModel):
    """CHANGED: Added the 'remaining' field as required."""
    image_id: str
    current_cost: float
    limit: float
    limit_reached: bool
    remaining: float # Added this field

class SetPaymentLimitRequest(BaseModel):
    limit: float

class SuccessResponse(BaseModel):
    success: bool

# --- BI Schemas (Updated for UI Team) ---

class HistoricalRevenuePoint(BaseModel):
    """CHANGED: Field renamed from 'value' to 'revenue'."""
    date: str
    revenue: float # Renamed from 'value'

class RevenueBIResponse(BaseModel):
    """CHANGED: Field renamed from 'monthly_growth_percent' to 'monthly_growth'."""
    total_revenue: float
    monthly_growth: float # Renamed from 'monthly_growth_percent'
    historical_data: List[HistoricalRevenuePoint]

class UsageBIResponse(BaseModel):
    total_customers: int
    active_images: int
    total_containers: int
    average_load: float


class OrchestratorStats(BaseModel):
    """
    Schema for the raw usage data coming from the orchestrator.
    """
    customer_id: str
    image_id: str
    container_id: str
    cpu_percent: float
    mem_usage_mb: float # Assuming memory usage is in Megabytes
