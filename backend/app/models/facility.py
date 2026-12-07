"""Healthcare facility model."""

from sqlalchemy import CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

FACILITY_TYPES = ("hospital", "specialty_hospital", "health_center", "clinic")


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = (
        CheckConstraint(
            "facility_type IN ('hospital', 'specialty_hospital', 'health_center', 'clinic')",
            name="facility_type_valid",
        ),
        CheckConstraint(
            "storage_capacity IS NULL OR storage_capacity > 0",
            name="facility_capacity_positive",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    facility_type: Mapped[str] = mapped_column(String(30))
    address: Mapped[str] = mapped_column(String(200))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    storage_capacity: Mapped[int | None]  # total units the store can hold

    inventory_batches: Mapped[list["InventoryBatch"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    consumption_records: Mapped[list["ConsumptionRecord"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    stock_policies: Mapped[list["StockPolicy"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Facility {self.code} {self.name!r}>"
