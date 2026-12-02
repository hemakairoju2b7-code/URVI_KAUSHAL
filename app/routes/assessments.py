"""
Database-backed crop assessment, prediction generation, prediction history,
and irrigation history routes.
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException

from app import database, prediction
from app.ranking import create_ranking
from app.recommendations import build_farmer_guidance, compute_history_trend
from app.schemas import dump_model, FieldPredictOverride, IrrigationRecordCreate
from app.weather import get_weather_for_field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Crop Assessments & History"])


def _find_missing_model_inputs(field_data: dict) -> list[str]:
    missing = []
    for col in prediction.REQUIRED_MODEL_FEATURES:
        val = field_data.get(col)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(col)
    return missing


@router.get("/fields/{field_id}/dashboard")
def get_field_dashboard(field_id: int):
    """
    Single efficient endpoint for the farmer Home / Today screen.
    Retrieves stored field details, latest prediction, latest irrigation record,
    prediction history summary/trend, and cached/available weather.
    """
    try:
        field = database.get_field(field_id)
    except Exception as exc:
        logger.error("Dashboard DB error for field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    if not field:
        raise HTTPException(status_code=404, detail="We could not find that field.")

    try:
        predictions = database.list_predictions(field_id, limit=20)
        irrigation_records = database.list_irrigation_records(field_id, limit=10)
    except Exception as exc:
        logger.error("Dashboard history DB error for field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    weather = get_weather_for_field(field, force_refresh=False)
    latest_prediction = predictions[0] if predictions else None
    latest_irrigation = irrigation_records[0] if irrigation_records else None
    missing_inputs = _find_missing_model_inputs(field)

    guidance = None
    if latest_prediction:
        guidance = build_farmer_guidance(
            predicted_stress=latest_prediction["predicted_stress"],
            priority_category=latest_prediction["priority_category"],
            water_deficit=float(latest_prediction["water_deficit"]),
            field=field,
            weather=weather if weather.get("available") else None,
        )

    trend = compute_history_trend(predictions)

    return {
        "field": field,
        "latest_prediction": latest_prediction,
        "guidance": guidance,
        "latest_irrigation": latest_irrigation,
        "weather": weather,
        "trend": trend,
        "missing_model_inputs": missing_inputs,
        "ready_for_prediction": len(missing_inputs) == 0,
        "prediction_count": len(predictions),
    }


@router.post("/fields/{field_id}/predict")
def run_field_prediction(field_id: int, overrides: Optional[FieldPredictOverride] = None):
    """
    Database-backed prediction workflow:
    1. Load stored field inputs from MySQL.
    2. Apply any newly provided missing inputs (and persist them to the field).
    3. Validate all required features for the existing trained model.
    4. Run existing prepare_input -> predict_stress -> create_ranking.
    5. Translate output into farmer-friendly WHAT / WHY / ACTION guidance.
    6. Save prediction to MySQL `predictions` table and return it.
    """
    try:
        field = database.get_field(field_id)
    except Exception as exc:
        logger.error("DB error loading field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    if not field:
        raise HTTPException(status_code=404, detail="We could not find that field.")

    override_data = dump_model(overrides, exclude_none=True) if overrides else {}
    override_data.pop("lang", None)

    if override_data:
        try:
            field = database.update_field_record(field_id, override_data)
        except Exception as exc:
            logger.error("Could not persist updated field inputs: %s", exc)
            raise HTTPException(status_code=503, detail="We could not save your updated field details.")

    missing = _find_missing_model_inputs(field)
    if missing:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Some field information is missing. Please add the required details to prepare your crop report.",
                "missing_fields": missing,
            },
        )

    model_input = {
        "location_id": field.get("location_id") or f"FIELD_{field_id}",
        **{col: field[col] for col in prediction.REQUIRED_MODEL_FEATURES},
    }

    try:
        X, _ = prediction.prepare_input([model_input])
        preds, probs = prediction.predict_stress(X)
        classes = list(prediction.rf_model.classes_)
        ranked = create_ranking([model_input], preds, probs, classes)
        top = ranked[0]
    except ValueError as exc:
        logger.warning("Validation error during prediction for field %s: %s", field_id, exc)
        raise HTTPException(
            status_code=400,
            detail="Some field details need to be checked before preparing your crop report.",
        )
    except Exception as exc:
        logger.error("Model prediction failed for field %s: %s", field_id, exc)
        raise HTTPException(
            status_code=503,
            detail="We could not prepare your crop report. Please try again.",
        )

    weather = get_weather_for_field(field, force_refresh=False)
    guidance = build_farmer_guidance(
        predicted_stress=top["predicted_stress"],
        priority_category=top["priority_category"],
        water_deficit=top["water_deficit"],
        field=field,
        weather=weather if weather.get("available") else None,
    )

    prob_map = {int(c): float(probs[0][idx]) for idx, c in enumerate(classes)}

    try:
        saved_prediction = database.save_prediction_record(
            {
                "field_id": field_id,
                "predicted_stress": top["predicted_stress"],
                "stress_label": guidance["stress_label"],
                "risk_score": top["risk_score"],
                "water_deficit": top["water_deficit"],
                "priority_score": top["priority_score"],
                "priority_category": top["priority_category"],
                "irrigation_rank": top.get("irrigation_rank", 1),
                "prob_low": round(prob_map.get(0, 0.0), 4),
                "prob_moderate": round(prob_map.get(1, 0.0), 4),
                "prob_high": round(prob_map.get(2, 0.0), 4),
                "recommendation_what": guidance["recommendation_what"],
                "recommendation_why": guidance["recommendation_why"],
                "recommendation_action": guidance["recommendation_action"],
                "irrigation_advice": guidance["irrigation_advice"],
                "input_snapshot": model_input,
                "status": "completed",
            }
        )
    except Exception as exc:
        logger.error("Failed to save prediction to DB for field %s: %s", field_id, exc)
        raise HTTPException(
            status_code=503,
            detail="We prepared your crop report, but could not save it right now. Please try again.",
        )

    return {
        "message": "Your crop report is ready.",
        "prediction": saved_prediction,
        "guidance": guidance,
    }


@router.get("/fields/{field_id}/predictions")
def get_prediction_history(field_id: int, limit: int = 30):
    try:
        field = database.get_field(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="We could not find that field.")
        history = database.list_predictions(field_id, limit=min(max(limit, 1), 100))
        trend = compute_history_trend(history)
        return {"predictions": history, "trend": trend, "count": len(history)}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to load prediction history: %s", exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")


@router.get("/fields/{field_id}/irrigation-history")
def get_irrigation_history(field_id: int, limit: int = 30):
    try:
        field = database.get_field(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="We could not find that field.")
        records = database.list_irrigation_records(field_id, limit=min(max(limit, 1), 100))
        return {"records": records, "count": len(records)}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to load irrigation history: %s", exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")


@router.post("/fields/{field_id}/irrigation-history", status_code=201)
def add_irrigation_record(field_id: int, payload: IrrigationRecordCreate):
    try:
        field = database.get_field(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="We could not find that field.")
        record = database.create_irrigation_record(field_id, dump_model(payload, exclude_none=True))
        return {"record": record, "message": "Irrigation record saved."}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to add irrigation record: %s", exc)
        raise HTTPException(status_code=503, detail="Could not save the irrigation record right now.")
