"""Medicine model."""

from sqlalchemy import CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Medicine(Base):
    """A medicine in the network catalogue.

    safety_stock, min_stock_threshold and standard_daily_consumption are network
    defaults for a baseline facility. Facility-specific values live in StockPolicy.
    """

    __tablename__ = "medicines"
    __table_args__ = (
        CheckConstraint("safety_stock >= 0", name="medicine_safety_stock_nonnegative"),
        CheckConstraint(
            "min_stock_threshold >= safety_stock", name="medicine_threshold_covers_safety"
        ),
        CheckConstraint(
            "standard_daily_consumption >= 0", name="medicine_daily_consumption_nonnegative"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    generic_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60))
    unit: Mapped[str] = mapped_column(String(30))
    min_stock_threshold: Mapped[int]
    safety_stock: Mapped[int]
    standard_daily_consumption: Mapped[float] = mapped_column(Float)

    inventory_batches: Mapped[list["InventoryBatch"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", passive_deletes=True
    )
    consumption_records: Mapped[list["ConsumptionRecord"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", passive_deletes=True
    )
    stock_policies: Mapped[list["StockPolicy"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", passive_deletes=True
    )
    supplier_offers: Mapped[list["SupplierMedicine"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", passive_deletes=True
    )
    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Medicine {self.code} {self.name!r}>"
