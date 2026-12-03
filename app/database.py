"""
MySQL database connection and parameterized query layer.
Preserves original get_connection(), insert_field(), and insert_prediction()
while adding complete relational queries for the farmer-facing application.
"""

from datetime import date, datetime
from decimal import Decimal
import json
import logging
from typing import Any, Optional

from app.config import settings

try:
    import mysql.connector
except ImportError:
    mysql = None

logger = logging.getLogger(__name__)


def _serialize_value(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def _serialize_row(row: Optional[dict]) -> Optional[dict]:
    if row is None:
        return None
    out = {}
    for k, v in row.items():
        if k in ("input_snapshot_json", "forecast_json") and isinstance(v, str):
            try:
                out[k] = json.loads(v)
            except Exception:
                out[k] = v
        else:
            out[k] = _serialize_value(v)
    return out


def get_connection():
    """Create a MySQL connection using environment variables (never hardcoded)."""
    if mysql is None:
        raise RuntimeError("mysql-connector-python is not installed.")
    return mysql.connector.connect(
        host=settings.DB_HOST,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        port=settings.DB_PORT,
        connection_timeout=5,
    )


def check_database_health() -> bool:
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        return True
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Preserved Legacy Helpers (backward compatible with original database.py)
# ---------------------------------------------------------------------------
def insert_field(field_name, crop_name, area, soil_moisture, temperature):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = """
            INSERT INTO fields (field_name, crop_name, area, soil_moisture_pct, air_temp_c)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(query, (field_name, crop_name, area, soil_moisture, temperature))
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()


def insert_prediction(field_id, stress_level, probability, water_deficit, priority):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        stress_labels = {0: "Normal", 1: "Attention", 2: "High Concern"}
        label = stress_labels.get(int(stress_level), "Attention")
        query = """
            INSERT INTO predictions (
                field_id, predicted_stress, stress_label, risk_score,
                water_deficit, priority_score, priority_category,
                recommendation_what, recommendation_why, recommendation_action, irrigation_advice
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(
            query,
            (
                field_id,
                int(stress_level),
                label,
                float(probability) * 100.0 if float(probability) <= 1.0 else float(probability),
                float(water_deficit),
                float(priority) if isinstance(priority, (int, float)) else 0.0,
                str(priority),
                label,
                "Recorded from prediction.",
                "Please check your field.",
                "Review irrigation guidance.",
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Crops Catalog Queries
# ---------------------------------------------------------------------------
def list_crops() -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT crop_id, crop_name, crop_name_te, crop_name_hi,
                   plant_category, default_moisture_dry, default_moisture_wet
            FROM crops
            ORDER BY plant_category, crop_name
            """
        )
        return [_serialize_row(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Fields Queries
# ---------------------------------------------------------------------------
FIELD_COLUMNS = [
    "location_id", "field_name", "crop_id", "crop_name", "crop_variety",
    "plant_category", "location_name", "latitude", "longitude",
    "area", "area_unit", "planting_date", "growth_stage", "irrigation_method",
    "soil_type", "bulk_density", "organic_matter_pct", "cation_exchange_capacity",
    "salinity_ec", "buffering_capacity", "soil_ph", "soil_moisture_pct",
    "soil_temp_c", "air_temp_c", "light_intensity_par", "moisture_regime",
    "thermal_regime", "nitrogen_ppm", "phosphorus_ppm", "potassium_ppm",
    "nutrient_balance", "moisture_limit_dry", "moisture_limit_wet", "ph_stress_flag",
]



def list_fields() -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT f.*,
                   p.prediction_id AS latest_prediction_id,
                   p.predicted_stress AS latest_predicted_stress,
                   p.stress_label AS latest_stress_label,
                   p.priority_category AS latest_priority_category,
                   p.predicted_at AS latest_predicted_at
            FROM fields f
            LEFT JOIN (
                SELECT p1.*
                FROM predictions p1
                INNER JOIN (
                    SELECT field_id,
                           MAX(prediction_id) AS latest_id
                    FROM predictions
                    GROUP BY field_id
                ) latest
                ON p1.prediction_id = latest.latest_id
            ) p
            ON p.field_id = f.field_id
            ORDER BY f.updated_at DESC, f.field_id ASC
            """
        )
        return [_serialize_row(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()



def get_field(field_id: int) -> Optional[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM fields WHERE field_id = %s", (field_id,))
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


def create_field_record(data: dict) -> dict:
    cols = [c for c in FIELD_COLUMNS if c in data and data[c] is not None]
    placeholders = ", ".join(["%s"] * len(cols))
    col_sql = ", ".join(cols)
    values = tuple(data[c] for c in cols)

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"INSERT INTO fields ({col_sql}) VALUES ({placeholders})", values)
        conn.commit()
        new_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()

    return get_field(new_id)


def update_field_record(field_id: int, data: dict) -> Optional[dict]:
    cols = [c for c in FIELD_COLUMNS if c in data and data[c] is not None]
    if not cols:
        return get_field(field_id)

    set_sql = ", ".join([f"{c} = %s" for c in cols])
    values = tuple(data[c] for c in cols) + (field_id,)

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"UPDATE fields SET {set_sql} WHERE field_id = %s", values)
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return get_field(field_id)


# ---------------------------------------------------------------------------
# Predictions Queries
# ---------------------------------------------------------------------------
def save_prediction_record(record: dict) -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = """
            INSERT INTO predictions (
                field_id, predicted_stress, stress_label, risk_score,
                water_deficit, priority_score, priority_category, irrigation_rank,
                prob_low, prob_moderate, prob_high,
                recommendation_what, recommendation_why, recommendation_action,
                irrigation_advice, input_snapshot_json, status
            ) VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
        """
        values = (
            record["field_id"],
            record["predicted_stress"],
            record["stress_label"],
            record["risk_score"],
            record["water_deficit"],
            record["priority_score"],
            record["priority_category"],
            record.get("irrigation_rank"),
            record.get("prob_low"),
            record.get("prob_moderate"),
            record.get("prob_high"),
            record["recommendation_what"],
            record["recommendation_why"],
            record["recommendation_action"],
            record["irrigation_advice"],
            json.dumps(record.get("input_snapshot")) if record.get("input_snapshot") is not None else None,
            record.get("status", "completed"),
        )
        cursor.execute(query, values)
        conn.commit()
        pred_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()

    return get_prediction(pred_id)


def get_prediction(prediction_id: int) -> Optional[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM predictions WHERE prediction_id = %s", (prediction_id,))
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


def get_latest_prediction(field_id: int) -> Optional[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT * FROM predictions
            WHERE field_id = %s
            ORDER BY predicted_at DESC, prediction_id DESC
            LIMIT 1
            """,
            (field_id,),
        )
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


def list_predictions(field_id: int, limit: int = 30) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT * FROM predictions
            WHERE field_id = %s
            ORDER BY predicted_at DESC, prediction_id DESC
            LIMIT %s
            """,
            (field_id, int(limit)),
        )
        return [_serialize_row(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Irrigation History Queries
# ---------------------------------------------------------------------------
def list_irrigation_records(field_id: int, limit: int = 30) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT * FROM irrigation_records
            WHERE field_id = %s
            ORDER BY irrigated_at DESC, record_id DESC
            LIMIT %s
            """,
            (field_id, int(limit)),
        )
        return [_serialize_row(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def create_irrigation_record(field_id: int, data: dict) -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        irrigated_at = data.get("irrigated_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            """
            INSERT INTO irrigation_records (
                field_id, irrigated_at, water_amount, water_unit, irrigation_method, notes
            ) VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                field_id,
                irrigated_at,
                data.get("water_amount"),
                data.get("water_unit"),
                data.get("irrigation_method"),
                data.get("notes"),
            ),
        )
        conn.commit()
        rec_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM irrigation_records WHERE record_id = %s", (rec_id,))
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Weather Cache Queries
# ---------------------------------------------------------------------------
def get_latest_weather_cache(field_id: int) -> Optional[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT * FROM weather_cache
            WHERE field_id = %s
            ORDER BY fetched_at DESC, weather_id DESC
            LIMIT 1
            """,
            (field_id,),
        )
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


def save_weather_cache(field_id: Optional[int], weather_data: dict) -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO weather_cache (
                field_id, location_name, temperature_c, humidity_pct,
                condition_text, condition_code, rain_probability_pct,
                expected_rainfall_mm, forecast_json, data_source
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                field_id,
                weather_data["location_name"],
                weather_data.get("temperature_c"),
                weather_data.get("humidity_pct"),
                weather_data.get("condition_text"),
                weather_data.get("condition_code"),
                weather_data.get("rain_probability_pct"),
                weather_data.get("expected_rainfall_mm"),
                json.dumps(weather_data.get("forecast", [])),
                weather_data.get("data_source", "open-meteo"),
            ),
        )
        conn.commit()
        wid = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM weather_cache WHERE weather_id = %s", (wid,))
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Preferences Queries
# ---------------------------------------------------------------------------
def get_preferences() -> dict:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT pref_key, pref_value FROM app_preferences")
        return {row["pref_key"]: row["pref_value"] for row in cursor.fetchall()}
    finally:
        cursor.close()
        conn.close()


def set_preference(pref_key: str, pref_value: str) -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO app_preferences (pref_key, pref_value)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE pref_value = VALUES(pref_value)
            """,
            (pref_key, pref_value),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    return {"pref_key": pref_key, "pref_value": pref_value}


# ---------------------------------------------------------------------------
# Analysis & Database Overview Queries
# ---------------------------------------------------------------------------
def get_crop_info(crop_name: str, crop_id: Optional[int] = None) -> Optional[dict]:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if crop_id is not None:
            cursor.execute("SELECT * FROM crops WHERE crop_id = %s", (crop_id,))
            row = cursor.fetchone()
            if row:
                return _serialize_row(row)
        cursor.execute("SELECT * FROM crops WHERE crop_name = %s", (crop_name,))
        return _serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()


def get_database_overview() -> dict:
    """Return real table counts and crop category breakdown from MySQL."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        counts = {}
        for table_name in ("fields", "crops", "predictions", "irrigation_records", "weather_cache"):
            cursor.execute(f"SELECT COUNT(*) AS cnt FROM {table_name}")
            row = cursor.fetchone()
            counts[table_name] = int(row["cnt"]) if row else 0

        cursor.execute(
            """
            SELECT plant_category, COUNT(*) AS field_count
            FROM fields
            GROUP BY plant_category
            ORDER BY field_count DESC
            """
        )
        categories = [_serialize_row(r) for r in cursor.fetchall()]

        return {
            "database_name": settings.DB_NAME,
            "table_counts": counts,
            "fields_by_category": categories,
        }
    finally:
        cursor.close()
        conn.close()
