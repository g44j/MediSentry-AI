"""What-if changes applied to an in-memory copy of the snapshot. The database is never touched."""

from dataclasses import replace
from datetime import timedelta

from app.services.snapshot import Snapshot


def apply_scenario(snapshot: Snapshot, demand_increase: int = 0, shipment_delay: int = 0,
                   inventory_reduction: int = 0) -> Snapshot:
    pairs = {}
    for key, pair in snapshot.pairs.items():
        batches = tuple(replace(b, quantity=b.quantity * (100 - inventory_reduction) // 100)
                        for b in pair.batches)
        shipments = pair.shipments
        if shipment_delay:
            shipments = tuple(
                replace(s, expected_arrival_date=max(s.expected_arrival_date, snapshot.as_of)
                        + timedelta(days=shipment_delay))
                for s in shipments)
        pairs[key] = replace(pair, batches=batches, shipments=shipments,
                             consumption=pair.consumption * (1 + demand_increase / 100))
    return replace(snapshot, pairs=pairs)