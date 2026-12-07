from datetime import date

import pandas as pd

from app.services.scenario import apply_scenario
from app.services.snapshot import BatchInfo, PairData, ShipmentInfo, Snapshot


def test_apply_scenario_changes_only_a_copy():
    pair = PairData(
        "F1", "Facility", "M1", "Medicine", "unit", 10, 20,
        (BatchInfo("B1", 100, date(2027, 1, 1)),),
        (ShipmentInfo("S1", 50, date(2026, 1, 5), "in_transit"),),
        pd.Series([10.0], index=pd.DatetimeIndex(["2025-12-31"])),
    )
    original = Snapshot(as_of=date(2026, 1, 1), pairs={("F1", "M1"): pair})

    changed = apply_scenario(original, 50, 7, 20).pairs[("F1", "M1")]

    assert changed.batches[0].quantity == 80
    assert changed.shipments[0].expected_arrival_date == date(2026, 1, 12)
    assert changed.consumption.iloc[0] == 15
    assert pair.batches[0].quantity == 100