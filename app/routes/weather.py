"""Weather API route using stored field location."""

import logging
from fastapi import APIRouter, HTTPException

from app import database
from app.weather import get_weather_for_field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Weather"])


@router.get("/fields/{field_id}/weather")
def get_field_weather(field_id: int, refresh: bool = False):
    try:
        field = database.get_field(field_id)
    except Exception as exc:
        logger.error("Weather route DB error for field %s: %s", field_id, exc)
        raise HTTPException(status_code=503, detail="Farm information is temporarily unavailable.")

    if not field:
        raise HTTPException(status_code=404, detail="We could not find that field.")

    return {"weather": get_weather_for_field(field, force_refresh=refresh)}
