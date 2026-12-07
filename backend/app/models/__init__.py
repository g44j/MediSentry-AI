"""Import every model here so Base.metadata knows about all tables."""

from app.models.consumption import ConsumptionRecord
from app.models.facility import Facility
from app.models.inventory_batch import InventoryBatch
from app.models.medicine import Medicine
from app.models.shipment import Shipment
from app.models.stock_policy import StockPolicy
from app.models.supplier import Supplier, SupplierMedicine
from app.models.transport_link import TransportLink

__all__ = [
    "ConsumptionRecord",
    "Facility",
    "InventoryBatch",
    "Medicine",
    "Shipment",
    "StockPolicy",
    "Supplier",
    "SupplierMedicine",
    "TransportLink",
]
