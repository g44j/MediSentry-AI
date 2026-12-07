"""Static reference data for the simulated network (all fictional)."""

from dataclasses import dataclass

HISTORY_DAYS = 90
TRANSPORT_KM_PER_DAY = 100.0  # effective road distance covered per day, incl. handling


@dataclass(frozen=True)
class FacilitySpec:
    code: str
    name: str
    facility_type: str
    address: str
    latitude: float
    longitude: float
    storage_capacity: int
    size_factor: float  # scales demand relative to a baseline facility
    formulary_level: int  # 1 = basic medicines only, 3 = full formulary


@dataclass(frozen=True)
class MedicineSpec:
    code: str
    name: str
    generic_name: str
    category: str
    unit: str
    std_daily: float  # baseline units per day at size_factor 1.0
    unit_cost: float  # simulated currency units
    shelf_life_months: int
    safety_days: int
    reorder_days: int
    level: int  # lowest formulary level that stocks it

    @property
    def shelf_life_days(self) -> int:
        return self.shelf_life_months * 30


@dataclass(frozen=True)
class SupplierSpec:
    code: str
    name: str
    contact_name: str
    contact_email: str
    contact_phone: str
    location: str
    reliability: float
    base_lead_days: int
    price_factor: float


FACILITIES = (
    FacilitySpec("FAC-001", "Riverside Central Hospital", "hospital",
                 "12 Riverside Road, Riverside (simulated)", 18.52, 73.86, 60000, 1.6, 3),
    FacilitySpec("FAC-002", "Northgate District Hospital", "hospital",
                 "4 Northgate Avenue, Northgate (simulated)", 19.60, 73.40, 40000, 1.1, 3),
    FacilitySpec("FAC-003", "Lakeview Community Health Center", "health_center",
                 "88 Lakeview Drive, Lakeview (simulated)", 18.90, 74.60, 12000, 0.6, 2),
    FacilitySpec("FAC-004", "Hillcrest Rural Clinic", "clinic",
                 "1 Hillcrest Lane, Hillcrest (simulated)", 17.90, 73.20, 5000, 0.25, 1),
    FacilitySpec("FAC-005", "Eastfield Primary Health Center", "health_center",
                 "27 Eastfield Road, Eastfield (simulated)", 18.40, 75.00, 10000, 0.5, 2),
    FacilitySpec("FAC-006", "Harbor City General Hospital", "hospital",
                 "300 Harbor Street, Harbor City (simulated)", 19.00, 72.85, 55000, 1.5, 3),
    FacilitySpec("FAC-007", "Westbrook Maternity and Children's Hospital", "specialty_hospital",
                 "9 Westbrook Court, Westbrook (simulated)", 18.70, 73.00, 25000, 0.8, 3),
    FacilitySpec("FAC-008", "Southvale Community Clinic", "clinic",
                 "15 Southvale Street, Southvale (simulated)", 17.70, 74.00, 6000, 0.3, 1),
)

MEDICINES = (
    MedicineSpec("MED-001", "Amoxicillin 500mg Capsules", "Amoxicillin", "Antibiotic", "capsule", 120, 0.06, 24, 14, 21, 1),
    MedicineSpec("MED-002", "Paracetamol 500mg Tablets", "Paracetamol", "Analgesic", "tablet", 300, 0.01, 36, 14, 21, 1),
    MedicineSpec("MED-003", "Oral Rehydration Salts", "Oral rehydration salts", "Rehydration", "sachet", 80, 0.15, 30, 14, 21, 1),
    MedicineSpec("MED-004", "Metformin 500mg Tablets", "Metformin", "Antidiabetic", "tablet", 200, 0.02, 36, 21, 30, 1),
    MedicineSpec("MED-005", "Amlodipine 5mg Tablets", "Amlodipine", "Antihypertensive", "tablet", 150, 0.03, 36, 21, 30, 1),
    MedicineSpec("MED-006", "Salbutamol 100mcg Inhaler", "Salbutamol", "Respiratory", "inhaler", 15, 2.50, 24, 21, 30, 1),
    MedicineSpec("MED-007", "Insulin Human Regular 100IU/mL", "Insulin human", "Antidiabetic", "vial", 12, 6.00, 18, 21, 30, 2),
    MedicineSpec("MED-008", "Ceftriaxone 1g Injection", "Ceftriaxone", "Antibiotic", "vial", 40, 0.90, 24, 14, 21, 2),
    MedicineSpec("MED-009", "Oxytocin 10IU Injection", "Oxytocin", "Maternal health", "ampoule", 25, 0.70, 18, 21, 30, 2),
    MedicineSpec("MED-010", "Artemether-Lumefantrine Tablets", "Artemether/Lumefantrine", "Antimalarial", "course", 20, 1.80, 24, 21, 30, 1),
    MedicineSpec("MED-011", "Zinc Sulfate 20mg Dispersible Tablets", "Zinc sulfate", "Supplement", "tablet", 90, 0.04, 30, 14, 21, 1),
    MedicineSpec("MED-012", "Omeprazole 20mg Capsules", "Omeprazole", "Gastrointestinal", "capsule", 100, 0.03, 30, 14, 21, 1),
    MedicineSpec("MED-013", "Atorvastatin 20mg Tablets", "Atorvastatin", "Cardiovascular", "tablet", 90, 0.05, 36, 14, 21, 2),
    MedicineSpec("MED-014", "Furosemide 40mg Tablets", "Furosemide", "Diuretic", "tablet", 60, 0.02, 36, 14, 21, 2),
    MedicineSpec("MED-015", "Enoxaparin 40mg Injection", "Enoxaparin", "Anticoagulant", "syringe", 10, 4.50, 24, 21, 30, 3),
    MedicineSpec("MED-016", "Hydrocortisone 100mg Injection", "Hydrocortisone", "Corticosteroid", "vial", 14, 1.20, 24, 21, 30, 3),
    MedicineSpec("MED-017", "Adrenaline 1mg/mL Injection", "Epinephrine", "Emergency", "ampoule", 10, 0.80, 24, 30, 45, 2),
    MedicineSpec("MED-018", "Normal Saline 0.9% 500mL", "Sodium chloride", "IV fluid", "bag", 70, 0.60, 36, 21, 30, 2),
    MedicineSpec("MED-019", "Ibuprofen 400mg Tablets", "Ibuprofen", "Analgesic", "tablet", 140, 0.02, 36, 14, 21, 1),
    MedicineSpec("MED-020", "Cotrimoxazole 480mg Tablets", "Sulfamethoxazole/Trimethoprim", "Antibiotic", "tablet", 110, 0.02, 36, 14, 21, 1),
    MedicineSpec("MED-021", "Iron and Folic Acid Tablets", "Ferrous sulfate/Folic acid", "Supplement", "tablet", 160, 0.015, 36, 14, 21, 1),
    MedicineSpec("MED-022", "Magnesium Sulfate 50% Injection", "Magnesium sulfate", "Maternal health", "ampoule", 18, 0.50, 24, 21, 30, 2),
)

SUPPLIERS = (
    SupplierSpec("SUP-001", "MediSource Wholesale Ltd", "Sales Desk", "orders@medisource.example",
                 "+00 555 0101", "Riverside Industrial Estate", 0.96, 4, 1.10),
    SupplierSpec("SUP-002", "Apex Generic Pharma", "Order Desk", "orders@apexgeneric.example",
                 "+00 555 0102", "Northgate Business Park", 0.90, 7, 0.95),
    SupplierSpec("SUP-003", "Unity Health Supplies", "Account Manager", "supply@unityhealth.example",
                 "+00 555 0103", "Lakeview Logistics Hub", 0.85, 10, 0.92),
    SupplierSpec("SUP-004", "Meridian Biologics", "Cold Chain Desk", "cold@meridianbio.example",
                 "+00 555 0104", "Harbor City Free Zone", 0.93, 9, 1.15),
    SupplierSpec("SUP-005", "Greenfield Pharmaceuticals", "Bulk Orders", "bulk@greenfieldpharma.example",
                 "+00 555 0105", "Greenfield Manufacturing Zone", 0.80, 14, 0.90),
    SupplierSpec("SUP-006", "SwiftCare Logistics", "Dispatch Desk", "dispatch@swiftcare.example",
                 "+00 555 0106", "Westbrook Distribution Centre", 0.88, 5, 1.05),
)
