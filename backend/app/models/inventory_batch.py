"""Inventory batch model (batch-level stock with expiry dates)."""

from datetime import date

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint("quantity_available >= 0", name="batch_quantity_nonnegative"),
        CheckConstraint("unit_cost >= 0", name="batch_unit_cost_nonnegative"),
        CheckConstraint("expiry_date > manufacturing_date", name="batch_expiry_after_manufacture"),
        Index("ix_batches_facility_medicine", "facility_id", "medicine_id"),
        Index("ix_batches_expiry", "expiry_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    batch_number: Mapped[str] = mapped_column(String(40), unique=True)
    quantity_available: Mapped[int]
    manufacturing_date: Mapped[date]
    expiry_date: Mapped[date]
    unit_cost: Mapped[float] = mapped_column(Float)

    facility: Mapped["Facility"] = relationship(back_populates="inventory_batches")
    medicine: Mapped["Medicine"] = relationship(back_populates="inventory_batches")

    def __repr__(self) -> str:
        return f"<InventoryBatch {self.batch_number} qty={self.quantity_available}>"
