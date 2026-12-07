"""Hand-designed demo situations.

These describe only DATA (stock, consumption level, policy, inbound shipments).
They never contain recommendations. Later milestones must calculate those.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BatchSpec:
    quantity: int
    days_to_expiry: int  # counted from the dataset's "as of" date


@dataclass(frozen=True)
class ShipmentSpec:
    quantity: int
    supplier_code: str
    days_until_arrival: int
    status: str


@dataclass(frozen=True)
class ScenarioSpec:
    key: str
    description: str
    facility_code: str
    medicine_code: str
    mean_daily: float
    batches: tuple[BatchSpec, ...]
    safety_stock: int | None = None  # None = derive from the medicine's safety days
    reorder_level: int | None = None
    shipments: tuple[ShipmentSpec, ...] = ()


SCENARIOS = (
    # A: about six days of Amoxicillin left and nothing on the way.
    ScenarioSpec(
        key="A_predicted_stockout",
        description="Eastfield PHC has roughly 6 days of Amoxicillin and no inbound shipment.",
        facility_code="FAC-005", medicine_code="MED-001", mean_daily=60,
        batches=(BatchSpec(240, 300), BatchSpec(120, 200)),
    ),
    # B: a large, comfortable Amoxicillin stock far above safety stock.
    ScenarioSpec(
        key="B_safe_surplus",
        description="Riverside Central holds about 50 days of Amoxicillin, far above safety stock.",
        facility_code="FAC-001", medicine_code="MED-001", mean_daily=190,
        batches=(BatchSpec(4500, 320), BatchSpec(3000, 240), BatchSpec(2000, 150)),
    ),
    # E: more units than facility A, but barely above a deliberately high safety stock.
    ScenarioSpec(
        key="E_unsafe_surplus",
        description="Lakeview HC looks well stocked but sits just above its safety stock.",
        facility_code="FAC-003", medicine_code="MED-001", mean_daily=70,
        batches=(BatchSpec(600, 280), BatchSpec(400, 190), BatchSpec(200, 120)),
        safety_stock=1150, reorder_level=1500,
    ),
    # C: a donor with a large Metformin batch that cannot be used up before expiry...
    ScenarioSpec(
        key="C_near_expiry_donor",
        description="Harbor City has a 5,000-unit Metformin batch expiring in 20 days.",
        facility_code="FAC-006", medicine_code="MED-004", mean_daily=200,
        batches=(BatchSpec(5000, 20), BatchSpec(3000, 400), BatchSpec(2000, 300)),
    ),
    # ...and a clinic that is short of Metformin and could use it.
    ScenarioSpec(
        key="C_near_expiry_recipient",
        description="Southvale Clinic has under 7 days of Metformin.",
        facility_code="FAC-008", medicine_code="MED-004", mean_daily=60,
        batches=(BatchSpec(250, 350), BatchSpec(150, 200)),
    ),
    # C (unsafe timing): a batch so close to expiry that transfer is pointless.
    ScenarioSpec(
        key="C_expiry_too_close",
        description="Hillcrest Clinic has an ORS batch expiring in 2 days.",
        facility_code="FAC-004", medicine_code="MED-003", mean_daily=20,
        batches=(BatchSpec(250, 2), BatchSpec(600, 200)),
    ),
    # D: a hospital short of Enoxaparin while every other hospital is barely above safety stock.
    ScenarioSpec(
        key="D_shortage_recipient",
        description="Westbrook Hospital is far below safety stock for Enoxaparin.",
        facility_code="FAC-007", medicine_code="MED-015", mean_daily=8,
        batches=(BatchSpec(40, 250), BatchSpec(20, 180)),
    ),
    ScenarioSpec(
        key="D_small_surplus_riverside",
        description="Riverside has only a small Enoxaparin surplus.",
        facility_code="FAC-001", medicine_code="MED-015", mean_daily=16,
        batches=(BatchSpec(200, 300), BatchSpec(180, 220)),
    ),
    ScenarioSpec(
        key="D_small_surplus_northgate",
        description="Northgate has only a tiny Enoxaparin surplus.",
        facility_code="FAC-002", medicine_code="MED-015", mean_daily=11,
        batches=(BatchSpec(150, 260), BatchSpec(100, 200)),
    ),
    ScenarioSpec(
        key="D_small_surplus_harbor",
        description="Harbor City has only a tiny Enoxaparin surplus.",
        facility_code="FAC-006", medicine_code="MED-015", mean_daily=15,
        batches=(BatchSpec(200, 280), BatchSpec(130, 200)),
    ),
    # F: stock is thin but a shipment is on the way (useful for delay simulation).
    ScenarioSpec(
        key="F_inbound_shipment",
        description="Harbor City has about 12 days of Ceftriaxone and a shipment due in 6 days.",
        facility_code="FAC-006", medicine_code="MED-008", mean_daily=60,
        batches=(BatchSpec(400, 330), BatchSpec(300, 240)),
        shipments=(ShipmentSpec(1200, "SUP-002", 6, "in_transit"),),
    ),
)

SCENARIO_LOOKUP = {(s.facility_code, s.medicine_code): s for s in SCENARIOS}
if len(SCENARIO_LOOKUP) != len(SCENARIOS):
    raise ValueError("Two scenarios target the same facility and medicine")
