"""Facility-specific stock policy (safety stock and reorder level)."""

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StockPolicy(Base):
    __tablename__ = "stock_policies"
    __table_args__ = (
        UniqueConstraint("facility_id", "medicine_id", name="uq_policy_facility_medicine"),
        CheckConstraint("safety_stock >= 0", name="policy_safety_nonnegative"),
        CheckConstraint("reorder_level >= safety_stock", name="policy_reorder_covers_safety"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    safety_stock: Mapped[int]
    reorder_level: Mapped[int]

    facility: Mapped["Facility"] = relationship(back_populates="stock_policies")
    medicine: Mapped["Medicine"] = relationship(back_populates="stock_policies")
