"""
Pydantic schemas — preserves all original schemas (FieldInput, MultipleFields,
PredictionResponse, RankingResponse) and adds schemas for the farmer-facing
database-backed endpoints. Compatible with both Pydantic v1 and v2.
"""

from typing import Optional, Union
from pydantic import BaseModel, Field

try:
    from pydantic import ConfigDict
    _HAS_V2 = True
except ImportError:
    ConfigDict = None
    _HAS_V2 = False


def dump_model(model: BaseModel, exclude_none: bool = False) -> dict:
    """Serialize a Pydantic model cleanly on both Pydantic v2 and v1."""
    if hasattr(model, "model_dump"):
        return model.model_dump(exclude_none=exclude_none)
    return model.dict(exclude_none=exclude_none)


# ---------------------------------------------------------------------------
# Preserved Original Schemas
# ---------------------------------------------------------------------------
class FieldInput(BaseModel):
    if _HAS_V2:
        model_config = ConfigDict(extra="forbid")
    else:
        class Config:
            extra = "forbid"

    location_id: Union[str, int]
    soil_type: str
    bulk_density: float
    organic_matter_pct: float
    cation_exchange_capacity: float
    salinity_ec: float
    buffering_capacity: float
    soil_ph: float
    soil_moisture_pct: float
    soil_temp_c: float
    air_temp_c: float
    light_intensity_par: float
    moisture_regime: str
    thermal_regime: str
    nitrogen_ppm: float
    phosphorus_ppm: float
    potassium_ppm: float
    nutrient_balance: str
    plant_category: str
    moisture_limit_dry: float
    moisture_limit_wet: float
    ph_stress_flag: int


class MultipleFields(BaseModel):
    fields: list[FieldInput]


class PredictionResponse(BaseModel):
    location_id: Union[str, int]
    predicted_stress: int
    risk_score: float
    water_deficit: float
    priority_score: float
    priority_category: str


class RankingResponse(BaseModel):
    fields: list[dict]


# ---------------------------------------------------------------------------
# Farmer-Facing Database-Backed Schemas
# ---------------------------------------------------------------------------
class FieldCreate(BaseModel):
    field_name: str = Field(..., min_length=1, max_length=120)
    crop_name: str = Field(..., min_length=1, max_length=100)
    crop_id: Optional[int] = None
    crop_variety: Optional[str] = Field(default=None, max_length=100)
    plant_category: str = Field(default="cereal")
    location_id: Optional[str] = Field(default=None, max_length=64)
    location_name: Optional[str] = Field(default=None, max_length=160)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    area: Optional[float] = Field(default=None, gt=0)
    area_unit: str = Field(default="acres", max_length=24)
    planting_date: Optional[str] = None
    growth_stage: Optional[str] = Field(default=None, max_length=64)
    irrigation_method: Optional[str] = Field(default=None, max_length=64)

    soil_type: Optional[str] = None
    bulk_density: Optional[float] = None
    organic_matter_pct: Optional[float] = None
    cation_exchange_capacity: Optional[float] = None
    salinity_ec: Optional[float] = None
    buffering_capacity: Optional[float] = None
    soil_ph: Optional[float] = None
    soil_moisture_pct: Optional[float] = None
    soil_temp_c: Optional[float] = None
    air_temp_c: Optional[float] = None
    light_intensity_par: Optional[float] = None
    moisture_regime: Optional[str] = None
    thermal_regime: Optional[str] = None
    nitrogen_ppm: Optional[float] = None
    phosphorus_ppm: Optional[float] = None
    potassium_ppm: Optional[float] = None
    nutrient_balance: Optional[str] = None
    moisture_limit_dry: Optional[float] = None
    moisture_limit_wet: Optional[float] = None
    ph_stress_flag: Optional[int] = None


class FieldUpdate(BaseModel):
    field_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    crop_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    crop_id: Optional[int] = None
    crop_variety: Optional[str] = Field(default=None, max_length=100)
    plant_category: Optional[str] = None
    location_name: Optional[str] = Field(default=None, max_length=160)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    area: Optional[float] = Field(default=None, gt=0)
    area_unit: Optional[str] = Field(default=None, max_length=24)
    planting_date: Optional[str] = None
    growth_stage: Optional[str] = Field(default=None, max_length=64)
    irrigation_method: Optional[str] = Field(default=None, max_length=64)

    soil_type: Optional[str] = None
    bulk_density: Optional[float] = None
    organic_matter_pct: Optional[float] = None
    cation_exchange_capacity: Optional[float] = None
    salinity_ec: Optional[float] = None
    buffering_capacity: Optional[float] = None
    soil_ph: Optional[float] = None
    soil_moisture_pct: Optional[float] = None
    soil_temp_c: Optional[float] = None
    air_temp_c: Optional[float] = None
    light_intensity_par: Optional[float] = None
    moisture_regime: Optional[str] = None
    thermal_regime: Optional[str] = None
    nitrogen_ppm: Optional[float] = None
    phosphorus_ppm: Optional[float] = None
    potassium_ppm: Optional[float] = None
    nutrient_balance: Optional[str] = None
    moisture_limit_dry: Optional[float] = None
    moisture_limit_wet: Optional[float] = None
    ph_stress_flag: Optional[int] = None


class FieldPredictOverride(BaseModel):
    soil_type: Optional[str] = None
    bulk_density: Optional[float] = None
    organic_matter_pct: Optional[float] = None
    cation_exchange_capacity: Optional[float] = None
    salinity_ec: Optional[float] = None
    buffering_capacity: Optional[float] = None
    soil_ph: Optional[float] = None
    soil_moisture_pct: Optional[float] = None
    soil_temp_c: Optional[float] = None
    air_temp_c: Optional[float] = None
    light_intensity_par: Optional[float] = None
    moisture_regime: Optional[str] = None
    thermal_regime: Optional[str] = None
    nitrogen_ppm: Optional[float] = None
    phosphorus_ppm: Optional[float] = None
    potassium_ppm: Optional[float] = None
    nutrient_balance: Optional[str] = None
    plant_category: Optional[str] = None
    moisture_limit_dry: Optional[float] = None
    moisture_limit_wet: Optional[float] = None
    ph_stress_flag: Optional[int] = None
    lang: str = Field(default="en")


class IrrigationRecordCreate(BaseModel):
    irrigated_at: Optional[str] = None
    water_amount: Optional[float] = Field(default=None, ge=0)
    water_unit: Optional[str] = Field(default=None, max_length=32)
    irrigation_method: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=500)


class PreferenceUpdate(BaseModel):
    pref_key: str = Field(..., min_length=1, max_length=64)
    pref_value: str = Field(..., min_length=1, max_length=255)
