"""Structured outputs of the intelligence engine."""

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"  # not enough valid data to judge


class IncomingShipment(BaseModel):
    reference: str
    quantity: int
    status: str
    supplier_code: str
    expected_arrival_date: date
    effective_arrival_date: date  # after clamping to today / adding the delay buffer


class HorizonProjection(BaseModel):
    horizon_days: int
    forecast_demand: float
    projected_stock: float  # end of the horizon, incoming stock and expiry losses included


class StockoutAssessment(BaseModel):
    as_of: date
    facility_code: str
    facility_name: str
    medicine_code: str
    medicine_name: str
    unit: str
    current_stock: float  # usable (not expired) stock
    expired_stock_excluded: float
    average_daily_demand: float
    forecast_method: str
    incoming_stock: float
    incoming_shipments: list[IncomingShipment]
    days_of_cover_without_incoming: float | None  # None = no stockout inside the simulation
    days_until_stockout: float | None  # counting incoming shipments
    estimated_stockout_date: date | None
    simulation_days: int
    projections: list[HorizonProjection]
    min_projected_stock_planning_horizon: float
    expected_expiry_loss_planning_horizon: float
    safety_stock: int
    reorder_level: int
    stock_position: float
    shortage_to_reorder_level: int
    risk_level: RiskLevel
    risk_reasons: list[str]
    explanation: str


class BatchExpiryAssessment(BaseModel):
    as_of: date
    facility_code: str
    facility_name: str
    medicine_code: str
    medicine_name: str
    batch_number: str
    quantity: int
    unit_cost: float
    expiry_date: date
    days_to_expiry: int
    expected_consumed_before_expiry: float
    quantity_at_risk: float
    value_at_risk: float
    earliest_window_days: int | None  # smallest configured window the batch falls into
    fastest_transport_days: int | None
    redistributable: bool
    redistribution_note: str
    explanation: str


class ExpirySummaryRow(BaseModel):
    key: str
    name: str
    batches: int
    total_quantity: int
    quantity_at_risk: float
    value_at_risk: float
    batches_expiring_within: dict[int, int]
    at_risk_not_redistributable: float


class ExpiryReport(BaseModel):
    as_of: date
    windows: list[int]
    batches: list[BatchExpiryAssessment]
    by_facility: list[ExpirySummaryRow]
    by_medicine: list[ExpirySummaryRow]
    skipped: list[str] = Field(default_factory=list)


class TransferBatch(BaseModel):
    batch_number: str
    quantity: int
    expiry_date: date
    days_to_expiry_at_arrival: int
    unit_cost: float
    at_risk_units_rescued: float  # units that would otherwise expire at the donor


class RejectedBatch(BaseModel):
    batch_number: str
    reason: str


class RejectedDonor(BaseModel):
    facility_code: str
    facility_name: str
    reason: str


class TransferRecommendation(BaseModel):
    medicine_code: str
    medicine_name: str
    unit: str
    donor_code: str
    donor_name: str
    recipient_code: str
    recipient_name: str
    quantity: int
    batches: list[TransferBatch]
    transport_days: int
    expected_arrival_date: date
    recipient_shortage_before: int
    recipient_shortage_addressed: int
    recipient_days_until_stockout: float | None
    arrives_before_stockout: bool | None
    donor_stock_before: float
    donor_stock_after: float
    donor_safety_stock: int
    donor_surplus_above_safety: float
    donor_min_projected_stock: float
    donor_protection_days: int
    expiry_units_rescued: float
    rejected_batches: list[RejectedBatch]
    explanation: str
    requires_human_approval: bool = True  # transfers are never executed automatically


class DonorOption(BaseModel):
    """A donor that was found feasible for a shortage (chosen or not)."""

    facility_code: str
    facility_name: str
    feasible_quantity: int
    transport_days: int
    expiry_units_rescued: float


class RedistributionOutcome(BaseModel):
    medicine_code: str
    medicine_name: str
    unit: str
    recipient_code: str
    recipient_name: str
    shortage: int
    transfers: list[TransferRecommendation]
    total_transferred: int
    remaining_shortage: int
    status: Literal["fully_addressed", "partially_addressed", "not_feasible"]
    rejected_donors: list[RejectedDonor]
    feasible_donors: list[DonorOption]  # every donor that could safely give, as first evaluated
    explanation: str


class SupplierOption(BaseModel):
    supplier_code: str
    supplier_name: str
    lead_time_days: int
    reliability_score: float
    unit_price: float
    minimum_order_quantity: int
    expected_arrival_date: date
    arrives_before_stockout: bool | None
    score: float  # lower is better


class ProcurementRecommendation(BaseModel):
    medicine_code: str
    medicine_name: str
    unit: str
    facility_code: str
    facility_name: str
    shortage_after_redistribution: int
    quantity_needed: int
    order_quantity: int  # rounded up to the supplier's minimum order multiple
    supplier_code: str | None
    supplier_name: str | None
    lead_time_days: int | None
    unit_price: float | None
    estimated_cost: float | None
    expected_arrival_date: date | None
    arrives_before_stockout: bool | None
    options: list[SupplierOption]
    explanation: str
    requires_human_approval: bool = True  # recommendation only; no order is created


class IntelligenceReport(BaseModel):
    as_of: date
    stockout: list[StockoutAssessment]
    expiry: ExpiryReport
    redistribution: list[RedistributionOutcome]
    procurement: list[ProcurementRecommendation]
    summary: dict[str, int]
