"""Safe redistribution of stock between facilities (recommendations only)."""

import math
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from app.schemas.intelligence import (
    DonorOption,
    RedistributionOutcome,
    RejectedBatch,
    RejectedDonor,
    RiskLevel,
    StockoutAssessment,
    TransferBatch,
    TransferRecommendation,
)
from app.services.config import DEFAULT_CONFIG, EngineConfig
from app.services.expiry import can_survive_transport, fefo_at_risk
from app.services.explanations import explain_outcome, explain_transfer
from app.services.simulation import Lot, simulate
from app.services.snapshot import BatchInfo, PairData, Snapshot
from app.services.stockout import counted_shipments, to_arrivals

Assessments = dict[tuple[str, str], StockoutAssessment]
_EPS = 1e-6


@dataclass
class PlanLine:
    batch: BatchInfo
    quantity: int
    days_to_expiry_at_arrival: int
    rescued: float = 0.0


@dataclass
class TransferEvaluation:
    """Result of testing one donor -> recipient transfer. quantity == 0 means not feasible."""

    donor_code: str
    recipient_code: str
    medicine_code: str
    quantity: int = 0
    lines: list[PlanLine] = field(default_factory=list)
    transport_days: int | None = None
    arrival_date: date | None = None
    rejected_batches: list[RejectedBatch] = field(default_factory=list)
    rejection_reason: str | None = None
    need: int = 0
    donor_stock_before: float = 0.0
    donor_stock_after: float = 0.0
    donor_min_projected: float = 0.0
    protection_days: int = 0
    rescued: float = 0.0


def protection_days(snapshot: Snapshot, medicine_code: str, transport_days: int, config: EngineConfig) -> int:
    """Planning period for the donor: transport time + fastest supplier lead time.

    That is how long the donor must hold its safety stock before a fresh order could arrive.
    """
    offers = snapshot.offers.get(medicine_code)
    lead = min(o.lead_time_days for o in offers) if offers else config.default_donor_protection_days
    return transport_days + lead


def _lots_after_removal(batches: list[BatchInfo], removal: dict[str, int], as_of: date) -> list[Lot]:
    return [Lot(b.batch_number, b.quantity - removal.get(b.batch_number, 0), b.expiry_date)
            for b in batches if b.expiry_date > as_of and b.quantity - removal.get(b.batch_number, 0) > 0]


def _donor_projection(lots: list[Lot], donor_pair: PairData, demand: float, as_of: date, days: int,
                      config: EngineConfig) -> tuple[float, float]:
    """(stock at the start of today, lowest end-of-day stock over `days`) for the donor."""
    arrivals = to_arrivals(counted_shipments(donor_pair, as_of, config))
    result = simulate(lots, arrivals, demand, as_of, days)
    return float(sum(l.quantity for l in lots)), min(result.end_of_day_stock) if result.end_of_day_stock else 0.0


def evaluate_transfer(snapshot: Snapshot, assessments: Assessments, donor_code: str, recipient_code: str,
                      medicine_code: str, *, need: int | None = None,
                      working: dict[tuple[str, str], list[BatchInfo]] | None = None,
                      config: EngineConfig = DEFAULT_CONFIG) -> TransferEvaluation:
    """Work out the largest transfer that is safe for donor, batches and recipient.

    A transfer is limited by (1) the recipient's shortage, (2) batches that keep enough shelf
    life after transport and that the recipient can actually use before expiry, and (3) the donor's
    safety stock over its planning period, checked by re-simulating the donor without the units sent.
    Batches are taken FEFO. Nothing in the database is changed.
    """
    ev = TransferEvaluation(donor_code, recipient_code, medicine_code)
    as_of = snapshot.as_of
    donor_pair = snapshot.pairs.get((donor_code, medicine_code))
    recipient_pair = snapshot.pairs.get((recipient_code, medicine_code))
    donor_a = assessments.get((donor_code, medicine_code))
    recipient_a = assessments.get((recipient_code, medicine_code))
    if donor_pair is None or recipient_pair is None or donor_a is None or recipient_a is None:
        ev.rejection_reason = "the donor or recipient does not stock this medicine"
        return ev
    if donor_a.risk_level == RiskLevel.UNKNOWN or recipient_a.risk_level == RiskLevel.UNKNOWN:
        ev.rejection_reason = "demand cannot be forecast for the donor or recipient (insufficient valid data)"
        return ev
    ev.need = recipient_a.shortage_to_reorder_level if need is None else int(need)
    if ev.need <= 0:
        ev.rejection_reason = "the recipient has no shortage"
        return ev
    days_between = snapshot.transport_days.get((donor_code, recipient_code))
    if days_between is None:
        ev.rejection_reason = "no transport link is defined between the two facilities"
        return ev
    if recipient_a.average_daily_demand <= 0:
        ev.rejection_reason = "the recipient has no forecast demand to absorb the stock"
        return ev

    ev.transport_days = days_between
    ev.arrival_date = as_of + timedelta(days=days_between)
    batches = list(working[(donor_code, medicine_code)]) if working is not None and (donor_code, medicine_code) in working \
        else list(donor_pair.batches)
    ev.protection_days = protection_days(snapshot, medicine_code, days_between, config)

    eligible: list[BatchInfo] = []
    for b in sorted(batches, key=lambda x: (x.expiry_date, x.batch_number)):
        if b.quantity <= 0:
            continue
        if b.expiry_date <= as_of:
            ev.rejected_batches.append(RejectedBatch(batch_number=b.batch_number, reason="already expired"))
            continue
        ok, why = can_survive_transport(b.expiry_date, ev.arrival_date, config.min_shelf_life_at_arrival_days)
        if ok:
            eligible.append(b)
        else:
            ev.rejected_batches.append(RejectedBatch(batch_number=b.batch_number, reason=why))

    usable = [b for b in batches if b.expiry_date > as_of and b.quantity > 0]
    ev.donor_stock_before = float(sum(b.quantity for b in usable))
    if not eligible:
        ev.rejection_reason = "no batch would keep enough shelf life after transport"
        ev.donor_stock_after = ev.donor_stock_before
        return ev

    # Plan: FEFO over eligible batches, capped by the recipient's need and by what it can use before expiry.
    at_risk = fefo_at_risk(batches, donor_a.average_daily_demand, as_of, config)
    plan: list[PlanLine] = []
    allocated, remaining_need = 0, ev.need
    for b in eligible:
        days_after = (b.expiry_date - ev.arrival_date).days
        usable_before_expiry = math.floor(recipient_a.average_daily_demand * days_after + _EPS)
        take = min(b.quantity, remaining_need, max(0, usable_before_expiry - allocated))
        if take > 0:
            plan.append(PlanLine(b, take, days_after, min(float(take), at_risk.get(b.batch_number, 0.0))))
            allocated += take
            remaining_need -= take
    if not plan:
        ev.rejection_reason = "the recipient could not use any eligible batch before it expires"
        ev.donor_stock_after = ev.donor_stock_before
        return ev

    def removal_for(total: int) -> dict[str, int]:
        left, removal = total, {}
        for line in plan:
            part = min(line.quantity, left)
            if part > 0:
                removal[line.batch.batch_number] = part
                left -= part
        return removal

    safety = donor_pair.safety_stock
    demand = donor_a.average_daily_demand

    def is_safe(total: int) -> tuple[bool, float]:
        lots = _lots_after_removal(batches, removal_for(total), as_of)
        start, lowest = _donor_projection(lots, donor_pair, demand, as_of, ev.protection_days, config)
        return (start >= safety - _EPS and lowest >= safety - _EPS), lowest

    lo, hi, best = 0, allocated, 0
    while lo <= hi:  # more removed => never more stock left, so binary search is valid
        mid = (lo + hi) // 2
        if is_safe(mid)[0]:
            best, lo = mid, mid + 1
        else:
            hi = mid - 1

    _, ev.donor_min_projected = is_safe(best)
    ev.donor_stock_after = ev.donor_stock_before - best
    if best == 0:
        ev.rejection_reason = (
            f"any transfer would breach its protected safety stock of {safety:,}: over the next "
            f"{ev.protection_days} days its stock is projected to fall to {ev.donor_min_projected:,.0f} "
            f"at the forecast demand of {demand:.1f}/day, leaving no safe surplus")
        return ev

    removal = removal_for(best)
    ev.quantity = best
    ev.lines = [replace(line, quantity=removal[line.batch.batch_number],
                        rescued=min(float(removal[line.batch.batch_number]), at_risk.get(line.batch.batch_number, 0.0)))
                for line in plan if line.batch.batch_number in removal]
    ev.rescued = sum(line.rescued for line in ev.lines)
    return ev


def _recommendation(ev: TransferEvaluation, snapshot: Snapshot, assessments: Assessments) -> TransferRecommendation:
    donor_pair = snapshot.pairs[(ev.donor_code, ev.medicine_code)]
    recipient_a = assessments[(ev.recipient_code, ev.medicine_code)]
    recipient_pair = snapshot.pairs[(ev.recipient_code, ev.medicine_code)]
    stockout_days = recipient_a.days_until_stockout
    rec = TransferRecommendation(
        medicine_code=ev.medicine_code, medicine_name=donor_pair.medicine_name, unit=donor_pair.unit,
        donor_code=ev.donor_code, donor_name=donor_pair.facility_name,
        recipient_code=ev.recipient_code, recipient_name=recipient_pair.facility_name,
        quantity=ev.quantity,
        batches=[TransferBatch(batch_number=l.batch.batch_number, quantity=l.quantity,
                               expiry_date=l.batch.expiry_date, days_to_expiry_at_arrival=l.days_to_expiry_at_arrival,
                               unit_cost=l.batch.unit_cost, at_risk_units_rescued=l.rescued) for l in ev.lines],
        transport_days=ev.transport_days, expected_arrival_date=ev.arrival_date,
        recipient_shortage_before=ev.need, recipient_shortage_addressed=ev.quantity,
        recipient_days_until_stockout=stockout_days,
        arrives_before_stockout=None if stockout_days is None else ev.transport_days <= stockout_days,
        donor_stock_before=ev.donor_stock_before, donor_stock_after=ev.donor_stock_after,
        donor_safety_stock=donor_pair.safety_stock,
        donor_surplus_above_safety=ev.donor_stock_before - donor_pair.safety_stock,
        donor_min_projected_stock=ev.donor_min_projected, donor_protection_days=ev.protection_days,
        expiry_units_rescued=ev.rescued, rejected_batches=ev.rejected_batches, explanation="")
    rec.explanation = explain_transfer(rec)
    return rec


def plan_redistribution(snapshot: Snapshot, assessments: Assessments,
                        config: EngineConfig = DEFAULT_CONFIG) -> list[RedistributionOutcome]:
    """One outcome per facility-medicine pair that is short of stock.

    Recipients are served most-urgent first. Each donor's batches are reduced in a private
    working copy as transfers are planned, so one donor is never promised the same stock twice.
    """
    working: dict[tuple[str, str], list[BatchInfo]] = {k: list(p.batches) for k, p in snapshot.pairs.items()}
    medicines = sorted({med for _, med in assessments})
    outcomes: list[RedistributionOutcome] = []

    for med in medicines:
        in_med = {fac: a for (fac, m), a in assessments.items() if m == med}
        recipients = sorted(
            (a for a in in_med.values() if a.risk_level != RiskLevel.UNKNOWN and a.shortage_to_reorder_level > 0),
            key=lambda a: (a.days_until_stockout if a.days_until_stockout is not None else math.inf,
                           -a.shortage_to_reorder_level, a.facility_code))
        for recipient in recipients:
            need = recipient.shortage_to_reorder_level
            transfers: list[TransferRecommendation] = []
            used: set[str] = set()
            first_pass: list[DonorOption] | None = None
            rejected: dict[str, str] = {}
            while need > 0:
                evaluations = []
                for donor in sorted(f for f in in_med if f != recipient.facility_code):
                    donor_a = in_med[donor]
                    ev = evaluate_transfer(snapshot, assessments, donor, recipient.facility_code, med,
                                           need=need, working=working, config=config)
                    if donor_a.shortage_to_reorder_level > 0:
                        # A facility that needs stock itself is never used as a donor.
                        rejected[donor] = (
                            f"it is itself short of {donor_a.medicine_name} (stock position "
                            f"{donor_a.stock_position:,.0f} is below its reorder level of {donor_a.reorder_level:,}"
                            f"; it holds {donor_a.current_stock - donor_a.safety_stock:,.0f} above its safety stock "
                            f"of {donor_a.safety_stock:,}), so it must keep its stock for its own demand")
                        continue
                    if ev.quantity > 0:
                        evaluations.append(ev)
                        rejected.pop(donor, None)
                    else:
                        rejected[donor] = ev.rejection_reason or "no safe quantity"
                if first_pass is None:
                    first_pass = [DonorOption(
                        facility_code=e.donor_code, facility_name=snapshot.pairs[(e.donor_code, med)].facility_name,
                        feasible_quantity=e.quantity, transport_days=e.transport_days,
                        expiry_units_rescued=e.rescued) for e in evaluations]
                if not evaluations:
                    break
                best = min(evaluations, key=lambda e: (-min(e.rescued, need), e.transport_days, -e.quantity, e.donor_code))
                key = (best.donor_code, med)
                for line in best.lines:
                    working[key] = [replace(b, quantity=b.quantity - line.quantity)
                                    if b.batch_number == line.batch.batch_number else b for b in working[key]]
                transfers.append(_recommendation(best, snapshot, assessments))
                used.add(best.donor_code)
                need -= best.quantity

            total = sum(t.quantity for t in transfers)
            pair = snapshot.pairs[(recipient.facility_code, med)]
            outcome = RedistributionOutcome(
                medicine_code=med, medicine_name=pair.medicine_name, unit=pair.unit,
                recipient_code=recipient.facility_code, recipient_name=pair.facility_name,
                shortage=recipient.shortage_to_reorder_level, transfers=transfers, total_transferred=total,
                remaining_shortage=recipient.shortage_to_reorder_level - total,
                status=("not_feasible" if total == 0 else
                        "fully_addressed" if need <= 0 else "partially_addressed"),
                rejected_donors=[RejectedDonor(facility_code=f, facility_name=snapshot.pairs[(f, med)].facility_name,
                                               reason=r) for f, r in sorted(rejected.items()) if f not in used],
                feasible_donors=first_pass or [], explanation="")
            outcome.explanation = explain_outcome(outcome)
            outcomes.append(outcome)
    return outcomes

