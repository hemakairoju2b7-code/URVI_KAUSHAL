"""
Database-backed field, crop catalog, model options, and preferences routes.
"""

import logging
from fastapi import APIRouter, HTTPException

from app import database, prediction
from app.schemas import dump_model, FieldCreate, FieldUpdate, PreferenceUpdate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Farm Fields"])


def _validate_categoricals(payload: dict):
    allowed = prediction.get_allowed_categories()
    for col, allowed_vals in allowed.items():
        val = payload.get(col)
        if val is not None and val not in allowed_vals:
            raise HTTPException(
                status_code=400,
                detail="Please choose one of the listed options for your field details.",
            )


@router.get("/crops")
def get_crops():
    try:
        return {"crops": database.list_crops()}
    except Exception as exc:
        logger.error("Failed to list crops: %s", exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")


@router.get("/model-options")
def get_model_options():
    """Return allowed dropdown categories from the existing model metadata."""
    return {
        "categories": prediction.get_allowed_categories(),
        "required_model_features": prediction.REQUIRED_MODEL_FEATURES,
    }


@router.get("/fields")
def get_fields():
    try:
        fields = database.list_fields()
        return {"fields": fields, "count": len(fields)}
    except Exception as exc:
        logger.error("Failed to retrieve fields: %s", exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")


@router.get("/fields/{field_id}")
def get_field_detail(field_id: int):
    try:
        field = database.get_field(field_id)
    except Exception as exc:
        logger.error("Failed to retrieve field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    if not field:
        raise HTTPException(status_code=404, detail="We could not find that field.")
    return {"field": field}


@router.post("/fields", status_code=201)
def create_field(payload: FieldCreate):
    data = dump_model(payload, exclude_none=True)
    _validate_categoricals(data)
    try:
        created = database.create_field_record(data)
        return {"field": created, "message": "Your field has been saved."}
    except Exception as exc:
        logger.error("Failed to create field: %s", exc)
        raise HTTPException(status_code=503, detail="We could not save your field right now. Please try again.")


@router.put("/fields/{field_id}")
def update_field(field_id: int, payload: FieldUpdate):
    data = dump_model(payload, exclude_none=True)
    _validate_categoricals(data)
    try:
        existing = database.get_field(field_id)
        if not existing:
            raise HTTPException(status_code=404, detail="We could not find that field.")
        updated = database.update_field_record(field_id, data)
        return {"field": updated, "message": "Your field details have been updated."}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to update field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="We could not update your field right now. Please try again.")


@router.get("/preferences")
def get_preferences():
    try:
        return {"preferences": database.get_preferences()}
    except Exception as exc:
        logger.warning("Preferences unavailable: %s", exc)
        return {"preferences": {}}


@router.put("/preferences")
def update_preference(payload: PreferenceUpdate):
    try:
        saved = database.set_preference(payload.pref_key, payload.pref_value)
        return {"preference": saved}
    except Exception as exc:
        logger.warning("Could not save preference: %s", exc)
        raise HTTPException(status_code=503, detail="Could not save your preference right now.")


@router.get("/analysis/{field_id}")
def get_field_analysis(field_id: int):
    """Return detailed crop profile, stored soil/environmental readings, and MySQL database overview."""
    try:
        field = database.get_field(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="We could not find that field.")
        overview = database.get_database_overview()
        crop_info = database.get_crop_info(field.get("crop_name", ""), field.get("crop_id"))
        latest_prediction = database.get_latest_prediction(field_id)
        all_fields = database.list_fields()
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to build analysis for field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    return {
        "field": field,
        "crop_info": crop_info,
        "latest_prediction": latest_prediction,
        "database_overview": overview,
        "all_fields": all_fields,
        "model_info": {
            "model_loaded": prediction.rf_model is not None,
            "input_feature_count": len(prediction.REQUIRED_MODEL_FEATURES),
            "encoded_feature_count": len(prediction.feature_columns) if prediction.feature_columns else 32,
        },
    }
