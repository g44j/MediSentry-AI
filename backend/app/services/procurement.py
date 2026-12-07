"""Procurement planning for shortages that redistribution cannot cover (recommendations only)."""

import math
from datetime import timedelta

from app.schemas.intelligence import (
    ProcurementRecommendation,
    RedistributionOutcome,
    RiskLevel,
    StockoutAssessment,
    SupplierOption,
)
from app.services.config import DEFAULT_CONFIG, EngineConfig
from app.services.explanations import explain_procurement
from app.services.snapshot import OfferInfo, Snapshot


def round_up_to_multiple(quantity: int, multiple: int) -> int:
    """Smallest multiple of `multiple` that is >= quantity (and at least one multiple)."""
    if multiple <= 0:
        raise ValueError("minimum order quantity must be positive")
    return max(multiple, math.ceil(quantity / multiple) * multiple)


def rank_suppliers(offers: tuple[OfferInfo, ...], assessment: StockoutAssessment,
                   config: EngineConfig = DEFAULT_CONFIG) -> list[SupplierOption]:
    """Rank suppliers; the first entry is the recommendation.

    1. Suppliers that can deliver before the projected stockout come first.
    2. Within each group, a weighted score (lower is better):
         w_lead * lead/max_lead + w_rel * (1 - reliability) + w_price * price/max_price
       Weights favour lead time when a stockout is projected within `high_days`.
    """
    if not offers:
        return []
    urgent = assessment.days_until_stockout is not None and assessment.days_until_stockout <= config.high_days
    w_lead, w_rel, w_price = config.weights_urgent if urgent else config.weights_normal
    max_lead = max(o.lead_time_days for o in offers)
    max_price = max(o.unit_price for o in offers) or 1.0
    options = []
    for o in offers:
        before = (None if assessment.days_until_stockout is None
                  else o.lead_time_days <= assessment.days_until_stockout)
        options.append(SupplierOption(
            supplier_code=o.supplier_code, supplier_name=o.supplier_name, lead_time_days=o.lead_time_days,
            reliability_score=o.reliability, unit_price=o.unit_price, minimum_order_quantity=o.minimum_order_quantity,
            expected_arrival_date=assessment.as_of + timedelta(days=o.lead_time_days), arrives_before_stockout=before,
            score=w_lead * o.lead_time_days / max_lead + w_rel * (1 - o.reliability) + w_price * o.unit_price / max_price))
    return sorted(options, key=lambda x: (x.arrives_before_stockout is False, x.score, x.supplier_code))


def plan_procurement(snapshot: Snapshot, assessments: dict[tuple[str, str], StockoutAssessment],
                     outcomes: list[RedistributionOutcome],
                     config: EngineConfig = DEFAULT_CONFIG) -> list[ProcurementRecommendation]:
    """Procure what is still missing after redistribution.

    quantity_needed = remaining shortage to the reorder level
                      + `procurement_cover_days` of forecast demand
    order_quantity  = quantity_needed rounded up to the chosen supplier's minimum order multiple.
    """
    recommendations = []
    for outcome in outcomes:
        if outcome.remaining_shortage <= 0:
            continue
        a = assessments[(outcome.recipient_code, outcome.medicine_code)]
        needed = outcome.remaining_shortage + math.ceil(a.average_daily_demand * config.procurement_cover_days)
        options = rank_suppliers(snapshot.offers.get(outcome.medicine_code, ()), a, config)
        best = options[0] if options else None
        order_qty = round_up_to_multiple(needed, best.minimum_order_quantity) if best else needed
        rec = ProcurementRecommendation(
            medicine_code=outcome.medicine_code, medicine_name=outcome.medicine_name, unit=outcome.unit,
            facility_code=outcome.recipient_code, facility_name=outcome.recipient_name,
            shortage_after_redistribution=outcome.remaining_shortage, quantity_needed=needed,
            order_quantity=order_qty,
            supplier_code=best.supplier_code if best else None, supplier_name=best.supplier_name if best else None,
            lead_time_days=best.lead_time_days if best else None, unit_price=best.unit_price if best else None,
            estimated_cost=order_qty * best.unit_price if best else None,
            expected_arrival_date=best.expected_arrival_date if best else None,
            arrives_before_stockout=best.arrives_before_stockout if best else None,
            options=options, explanation="")
        rec.explanation = explain_procurement(rec, a.average_daily_demand, a.days_until_stockout)
        recommendations.append(rec)
    return recommendations
