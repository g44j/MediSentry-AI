"""Transport time between two facilities (needed later for redistribution)."""

from sqlalchemy import CheckConstraint, Float, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TransportLink(Base):
    __tablename__ = "transport_links"
    __table_args__ = (
        UniqueConstraint("from_facility_id", "to_facility_id", name="uq_transport_pair"),
        CheckConstraint("from_facility_id <> to_facility_id", name="transport_distinct_facilities"),
        CheckConstraint("distance_km > 0", name="transport_distance_positive"),
        CheckConstraint("transport_days >= 1", name="transport_days_at_least_one"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    from_facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    to_facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"))
    distance_km: Mapped[float] = mapped_column(Float)
    transport_days: Mapped[int]

    origin: Mapped["Facility"] = relationship(foreign_keys=[from_facility_id])
    destination: Mapped["Facility"] = relationship(foreign_keys=[to_facility_id])
