"""Plain-language explanations built ONLY from already-calculated values.

Every number in a sentence comes from a field of the result being explained.
"""

from app.schemas.intelligence import (
    BatchExpiryAssessment,
    ProcurementRecommendation,
    RedistributionOutcome,
    RiskLevel,
    StockoutAssessment,
    TransferRecommendation,
)


def n(value: float) -> str:
    """Format a quantity with thousands separators and no decimals."""
    return f"{value:,.0f}"


def pl(unit: str) -> str:
    """Unit label that reads naturally after any number, e.g. "vial(s)"."""
    return f"{unit}(s)"


def explain_stockout(a: StockoutAssessment) -> str:
    if a.risk_level == RiskLevel.UNKNOWN:
        return (f"{a.facility_name}: stockout risk for {a.medicine_name} cannot be assessed "
                f"because the demand forecast failed ({a.risk_reasons[0]}).")
    incoming = a.incoming_shipments
    parts = []
    if a.days_of_cover_without_incoming is not None:
        parts.append(
            f"{a.facility_name} has approximately {a.days_of_cover_without_incoming:.1f} days of "
            f"{a.medicine_name} remaining ({n(a.current_stock)} {pl(a.unit)} usable stock at a forecast demand of "
            f"{a.average_daily_demand:.1f} {pl(a.unit)}/day)")
    else:
        parts.append(
            f"{a.facility_name} has {n(a.current_stock)} {pl(a.unit)} of usable {a.medicine_name}, which covers more than "
            f"{a.simulation_days} days at a forecast demand of {a.average_daily_demand:.1f} {pl(a.unit)}/day")
    if incoming:
        dates = ", ".join(str(s.effective_arrival_date) for s in incoming)
        parts[0] += (f", and {len(incoming)} incoming shipment(s) totalling {n(a.incoming_stock)} {pl(a.unit)} "
                     f"are counted (expected {dates})")
    else:
        parts[0] += ", with no incoming shipment"
    parts[0] += "."
    if a.days_until_stockout is not None:
        prefix = "Even counting incoming stock, a" if incoming else "A"
        parts.append(f"{prefix} stockout is projected on {a.estimated_stockout_date} "
                     f"({a.days_until_stockout:.1f} days from {a.as_of}).")
    elif incoming:
        parts.append(f"With the incoming shipment(s) no stockout is projected within {a.simulation_days} days.")
    side = "above" if a.current_stock >= a.safety_stock else "below"
    parts.append(f"Usable stock is {side} the safety stock of {n(a.safety_stock)} {pl(a.unit)}; "
                 f"the reorder level is {n(a.reorder_level)} {pl(a.unit)}.")
    reasons = "; ".join(a.risk_reasons) if a.risk_reasons else "no warning signs"
    parts.append(f"Risk level: {a.risk_level.value.upper()} ({reasons}).")
    return " ".join(parts)


def explain_expiry_batch(b: BatchExpiryAssessment) -> str:
    if b.days_to_expiry <= 0:
        return (f"Batch {b.batch_number} ({n(b.quantity)} units) at {b.facility_name} is already past its expiry "
                f"date {b.expiry_date}; all {n(b.quantity)} units are unusable.")
    text = (f"Batch {b.batch_number} ({n(b.quantity)} units) at {b.facility_name} expires on {b.expiry_date} "
            f"({b.days_to_expiry} days). Using the forecast demand with First-Expiry-First-Out, about "
            f"{n(b.expected_consumed_before_expiry)} units will be used before expiry, leaving "
            f"{n(b.quantity_at_risk)} units at risk.")
    return f"{text} {b.redistribution_note}"


def explain_transfer(t: TransferRecommendation) -> str:
    batches = ", ".join(f"{b.batch_number} ({n(b.quantity)} units, expires {b.expiry_date}, "
                        f"{b.days_to_expiry_at_arrival} days after arrival)" for b in t.batches)
    stock_note = (f"{t.recipient_name} has about {t.recipient_days_until_stockout:.1f} days of stock left "
                  if t.recipient_days_until_stockout is not None
                  else f"{t.recipient_name} is projected to stay in stock ")
    stock_note += (f"and is {n(t.recipient_shortage_before)} {pl(t.unit)} short of its reorder level.")
    donor = (f"{t.donor_name} holds {n(t.donor_stock_before)} {pl(t.unit)}, {n(t.donor_surplus_above_safety)} above its "
             f"safety stock of {n(t.donor_safety_stock)}. After sending {n(t.quantity)} it keeps "
             f"{n(t.donor_stock_after)}, and its projected stock stays at or above "
             f"{n(t.donor_min_projected_stock)} for the next {t.donor_protection_days} days "
             f"(transport plus the fastest supplier lead time), never below the safety stock.")
    shelf = (f"Selected batches (FEFO): {batches}. Every batch keeps at least the required shelf life on arrival, "
             f"so the transfer is feasible.")
    rescue = (f" {n(t.expiry_units_rescued)} of these units would otherwise expire unused at {t.donor_name}."
              if round(t.expiry_units_rescued) >= 1 else "")
    if t.arrives_before_stockout is None:
        timing = ""
    elif t.arrives_before_stockout:
        timing = " The transfer arrives before the projected stockout."
    else:
        timing = " WARNING: the transfer arrives after the projected stockout date."
    return (f"Transfer {n(t.quantity)} {pl(t.unit)} of {t.medicine_name} from {t.donor_name} to {t.recipient_name}. "
            f"{stock_note} {donor} {shelf} Transport takes {t.transport_days} day(s); expected arrival "
            f"{t.expected_arrival_date}.{timing}{rescue} Human approval is required before execution.")


def explain_outcome(o: RedistributionOutcome) -> str:
    head = (f"{o.recipient_name} needs {n(o.shortage)} {pl(o.unit)} of {o.medicine_name} to reach its reorder level.")
    if o.status == "not_feasible":
        reasons = "; ".join(f"{d.facility_name}: {d.reason}" for d in o.rejected_donors) or "no other facility stocks it"
        return f"{head} Redistribution is not feasible. {reasons}."
    tail = (f"Safe transfers cover {n(o.total_transferred)} {pl(o.unit)}"
            + (f"; {n(o.remaining_shortage)} {pl(o.unit)} still has to be procured." if o.remaining_shortage
               else ", fully covering the shortage."))
    return f"{head} {tail}"


def explain_procurement(p: ProcurementRecommendation, avg_daily: float,
                        stockout_in_days: float | None) -> str:
    base = (f"After redistribution {p.facility_name} is still {n(p.shortage_after_redistribution)} {pl(p.unit)} short "
            f"of its reorder level for {p.medicine_name}, so procurement is required. The quantity needed is "
            f"{n(p.quantity_needed)} {pl(p.unit)} (shortage plus cover for the planning period at "
            f"{avg_daily:.1f} {pl(p.unit)}/day).")
    if p.supplier_code is None:
        return f"{base} No supplier is on record for this medicine, so no supplier can be recommended."
    arrive = ("" if p.arrives_before_stockout is None else
              (" The delivery should arrive before the projected stockout." if p.arrives_before_stockout else
               f" WARNING: delivery ({p.expected_arrival_date}) is later than the projected stockout "
               f"({stockout_in_days:.1f} days away), so interim measures are needed."))
    return (f"{base} Recommended supplier: {p.supplier_name} ({p.lead_time_days} day lead time, "
            f"{p.unit_price:.4f} per {p.unit}, order {n(p.order_quantity)} {pl(p.unit)} after rounding to the minimum order "
            f"multiple, estimated cost {p.estimated_cost:,.2f}).{arrive} This is a recommendation only; "
            f"no order has been placed.")
