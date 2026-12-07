"""Read-only check: Amoxicillin stock per facility."""

from sqlalchemy import text

from app.db.session import get_engine

QUERY = text("""
    SELECT f.code, f.name, SUM(b.quantity_available) AS on_hand, MIN(b.expiry_date) AS earliest_expiry
    FROM inventory_batches b
    JOIN facilities f ON f.id = b.facility_id
    JOIN medicines m ON m.id = b.medicine_id
    WHERE m.code = :code
    GROUP BY f.code, f.name
    ORDER BY f.code
""")

with get_engine().connect() as connection:
    for row in connection.execute(QUERY, {"code": "MED-001"}):
        print(row.code, "|", row.name, "|", row.on_hand, "|", row.earliest_expiry)
