export type RiskLevel = 'critical' | 'high' | 'medium' | 'low' | 'unknown'

export interface IncomingShipment {
  reference: string
  quantity: number
  status: string
  supplier_code: string
  expected_arrival_date: string
  effective_arrival_date: string
}

export interface StockoutAssessment {
  as_of: string
  facility_code: string
  facility_name: string
  medicine_code: string
  medicine_name: string
  unit: string
  current_stock: number
  expired_stock_excluded: number
  average_daily_demand: number
  forecast_method: string
  incoming_stock: number
  incoming_shipments: IncomingShipment[]
  days_of_cover_without_incoming: number | null
  days_until_stockout: number | null
  estimated_stockout_date: string | null
  simulation_days: number
  projections: { horizon_days: number; forecast_demand: number; projected_stock: number }[]
  min_projected_stock_planning_horizon: number
  expected_expiry_loss_planning_horizon: number
  safety_stock: number
  reorder_level: number
  stock_position: number
  shortage_to_reorder_level: number
  risk_level: RiskLevel
  risk_reasons: string[]
  explanation: string
}

export interface BatchExpiryAssessment {
  as_of: string
  facility_code: string
  facility_name: string
  medicine_code: string
  medicine_name: string
  batch_number: string
  quantity: number
  unit_cost: number
  expiry_date: string
  days_to_expiry: number
  expected_consumed_before_expiry: number
  quantity_at_risk: number
  value_at_risk: number
  earliest_window_days: number | null
  fastest_transport_days: number | null
  redistributable: boolean
  redistribution_note: string
  explanation: string
}

export interface ExpirySummaryRow {
  key: string
  name: string
  batches: number
  total_quantity: number
  quantity_at_risk: number
  value_at_risk: number
  batches_expiring_within: Record<string, number>
  at_risk_not_redistributable: number
}

export interface TransferRecommendation {
  medicine_code: string
  medicine_name: string
  unit: string
  donor_code: string
  donor_name: string
  recipient_code: string
  recipient_name: string
  quantity: number
  batches: {
    batch_number: string
    quantity: number
    expiry_date: string
    days_to_expiry_at_arrival: number
    unit_cost: number
    at_risk_units_rescued: number
  }[]
  transport_days: number
  expected_arrival_date: string
  recipient_shortage_before: number
  recipient_shortage_addressed: number
  recipient_days_until_stockout: number | null
  arrives_before_stockout: boolean | null
  donor_stock_before: number
  donor_stock_after: number
  donor_safety_stock: number
  donor_surplus_above_safety: number
  donor_min_projected_stock: number
  donor_protection_days: number
  expiry_units_rescued: number
  rejected_batches: { batch_number: string; reason: string }[]
  explanation: string
  requires_human_approval: boolean
}

export interface RedistributionOutcome {
  medicine_code: string
  medicine_name: string
  unit: string
  recipient_code: string
  recipient_name: string
  shortage: number
  transfers: TransferRecommendation[]
  total_transferred: number
  remaining_shortage: number
  status: 'fully_addressed' | 'partially_addressed' | 'not_feasible'
  rejected_donors: { facility_code: string; facility_name: string; reason: string }[]
  feasible_donors: {
    facility_code: string
    facility_name: string
    feasible_quantity: number
    transport_days: number
    expiry_units_rescued: number
  }[]
  explanation: string
}

export interface SupplierOption {
  supplier_code: string
  supplier_name: string
  lead_time_days: number
  reliability_score: number
  unit_price: number
  minimum_order_quantity: number
  expected_arrival_date: string
  arrives_before_stockout: boolean | null
  score: number
}

export interface ProcurementRecommendation {
  medicine_code: string
  medicine_name: string
  unit: string
  facility_code: string
  facility_name: string
  shortage_after_redistribution: number
  quantity_needed: number
  order_quantity: number
  supplier_code: string | null
  supplier_name: string | null
  lead_time_days: number | null
  unit_price: number | null
  estimated_cost: number | null
  expected_arrival_date: string | null
  arrives_before_stockout: boolean | null
  options: SupplierOption[]
  explanation: string
  requires_human_approval: boolean
}

export interface IntelligenceReport {
  as_of: string
  stockout: StockoutAssessment[]
  expiry: {
    as_of: string
    windows: number[]
    batches: BatchExpiryAssessment[]
    by_facility: ExpirySummaryRow[]
    by_medicine: ExpirySummaryRow[]
    skipped: string[]
  }
  redistribution: RedistributionOutcome[]
  procurement: ProcurementRecommendation[]
  summary: Record<string, number>
}