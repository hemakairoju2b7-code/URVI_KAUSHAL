"""
Preserved original API endpoints (/health, /predict, /rank-fields).
Maintains full backward compatibility with existing integrations.
"""

import logging
from fastapi import APIRouter, HTTPException

from app import database, prediction
from app.ranking import create_ranking
from app.schemas import dump_model, FieldInput, MultipleFields, PredictionResponse, RankingResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Core Model API"])


@router.get("/health")
def health():
    return {
        "status": "healthy",
        "model_loaded": prediction.rf_model is not None,
        "database_connected": database.check_database_health(),
    }


@router.post("/predict", response_model=PredictionResponse)
def predict_field(field: FieldInput):
    try:
        field_data = dump_model(field)
        X, _ = prediction.prepare_input([field_data])
        predictions, probabilities = prediction.predict_stress(X)
        result = create_ranking(
            [field_data],
            predictions,
            probabilities,
            prediction.rf_model.classes_,
        )
        return result[0]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        logger.error("Model runtime error on /predict: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="We could not prepare your crop report right now. Please try again.",
        )


@router.post("/rank-fields", response_model=RankingResponse)
def rank_fields(data: MultipleFields):
    if len(data.fields) == 0:
        raise HTTPException(status_code=400, detail="Please provide at least one field")
    try:
        fields = [dump_model(field) for field in data.fields]
        X, _ = prediction.prepare_input(fields)
        predictions, probabilities = prediction.predict_stress(X)
        results = create_ranking(
            fields,
            predictions,
            probabilities,
            prediction.rf_model.classes_,
        )
        return {"fields": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        logger.error("Model runtime error on /rank-fields: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="We could not prepare your crop report right now. Please try again.",
        )
