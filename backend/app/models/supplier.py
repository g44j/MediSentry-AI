"""Supplier and supplier-medicine (procurement terms) models."""

from sqlalchemy import CheckConstraint, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        CheckConstraint(
            "reliability_score >= 0 AND reliability_score <= 1", name="supplier_reliability_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    contact_name: Mapped[str] = mapped_column(String(80))  # simulated
    contact_email: Mapped[str] = mapped_column(String(120))  # simulated (.example domain)
    contact_phone: Mapped[str] = mapped_column(String(30))  # simulated
    location: Mapped[str] = mapped_column(String(120))
    reliability_score: Mapped[float] = mapped_column(Float)  # 0.0 (poor) to 1.0 (excellent)

    offers: Mapped[list["SupplierMedicine"]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan", passive_deletes=True
    )
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="supplier")

    def __repr__(self) -> str:
        return f"<Supplier {self.code} {self.name!r}>"


class SupplierMedicine(Base):
    """Procurement terms: what a supplier charges and how long it takes to deliver."""

    __tablename__ = "supplier_medicines"
    __table_args__ = (
        UniqueConstraint("supplier_id", "medicine_id", name="uq_supplier_medicine"),
        CheckConstraint("lead_time_days > 0", name="offer_lead_time_positive"),
        CheckConstraint("minimum_order_quantity > 0", name="offer_moq_positive"),
        CheckConstraint("unit_price >= 0", name="offer_price_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    lead_time_days: Mapped[int]
    minimum_order_quantity: Mapped[int]
    unit_price: Mapped[float] = mapped_column(Float)

    supplier: Mapped["Supplier"] = relationship(back_populates="offers")
    medicine: Mapped["Medicine"] = relationship(back_populates="supplier_offers")
