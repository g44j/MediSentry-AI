"""Historical consumption model (one row per facility, medicine and day)."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ConsumptionRecord(Base):
    __tablename__ = "consumption_records"
    __table_args__ = (
        CheckConstraint("quantity_consumed >= 0", name="consumption_quantity_nonnegative"),
        UniqueConstraint(
            "facility_id", "medicine_id", "consumption_date", name="uq_consumption_per_day"
        ),
        Index("ix_consumption_facility_medicine", "facility_id", "medicine_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    consumption_date: Mapped[date]
    quantity_consumed: Mapped[int]

    facility: Mapped["Facility"] = relationship(back_populates="consumption_records")
    medicine: Mapped["Medicine"] = relationship(back_populates="consumption_records")
