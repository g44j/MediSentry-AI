"""Incoming shipment model (stock that has been ordered but not yet received)."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

SHIPMENT_STATUSES = ("ordered", "in_transit", "delayed", "delivered", "cancelled")


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="shipment_quantity_positive"),
        CheckConstraint(
            "status IN ('ordered', 'in_transit', 'delayed', 'delivered', 'cancelled')",
            name="shipment_status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(30), unique=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"))
    quantity: Mapped[int]
    expected_arrival_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(20))

    facility: Mapped["Facility"] = relationship(back_populates="shipments")
    medicine: Mapped["Medicine"] = relationship(back_populates="shipments")
    supplier: Mapped["Supplier"] = relationship(back_populates="shipments")
