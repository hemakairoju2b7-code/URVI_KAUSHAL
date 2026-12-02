"""
Automated End-to-End Test Suite for Crop Stress & Irrigation Assistant.
Tests:
  1. Empty database state (0 fields)
  2. Creating 1 field & updating field details
  3. Multiple fields listing & selection
  4. Missing model inputs validation (friendly 422 message)
  5. Prediction success (real prepare_input + ranking + guidance + DB persistence)
  6. Prediction history retrieval & crop progress trend (insufficient_data -> improving)
  7. Irrigation history retrieval & creation
  8. Weather service unavailable (graceful fallback without breaking dashboard)
  9. Model prediction failure (friendly 503 error, zero stack trace exposure)
 10. Database unavailable (friendly 503 error, zero SQL error exposure)
 11. Preserved legacy endpoints (/health, /predict, /rank-fields)
 12. Frontend static serving + design constraint checks (palette, no login, no "Did you do this?")

Note: Uses an in-memory SQLite adapter for MySQL queries and a deterministic
stub for the 1.03 GB Random Forest artifact so tests run fast in any environment
without touching production code or requiring a live MySQL daemon.
"""

import json
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app import database, prediction
from app.main import app


class SQLiteCursorAdapter:
    """Translates MySQL %s placeholders and dictionary=True cursor to SQLite for testing."""

    def __init__(self, conn: sqlite3.Connection, dictionary: bool = False):
        self._conn = conn
        self._dictionary = dictionary
        self._cursor = conn.cursor()
        self.lastrowid = None

    def execute(self, query: str, params=None):
        sql = query.replace("%s", "?")
        # Translate MySQL ON DUPLICATE KEY UPDATE for preferences test
        if "ON DUPLICATE KEY UPDATE" in sql:
            sql = "INSERT OR REPLACE INTO app_preferences (pref_key, pref_value) VALUES (?, ?)"
        self._cursor.execute(sql, params or ())
        self.lastrowid = self._cursor.lastrowid

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        if self._dictionary:
            cols = [d[0] for d in self._cursor.description]
            return dict(zip(cols, row))
        return row

    def fetchall(self):
        rows = self._cursor.fetchall()
        if self._dictionary:
            cols = [d[0] for d in self._cursor.description]
            return [dict(zip(cols, r)) for r in rows]
        return rows

    def close(self):
        self._cursor.close()


class SQLiteConnAdapter:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def cursor(self, dictionary: bool = False):
        return SQLiteCursorAdapter(self._conn, dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def close(self):
        pass  # Keep shared in-memory DB alive across test calls


class StubRandomForest:
    """Lightweight stand-in for testing only (production loads models/irrigation_model.pkl)."""

    classes_ = np.array([0, 1, 2])

    def __init__(self, stress_class=1, probs=(0.15, 0.70, 0.15)):
        self._stress = stress_class
        self._probs = probs

    def predict(self, X):
        return np.array([self._stress for _ in range(len(X))])

    def predict_proba(self, X):
        return np.array([list(self._probs) for _ in range(len(X))])


def create_test_sqlite_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript(
        """
        CREATE TABLE crops (
            crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop_name TEXT NOT NULL UNIQUE,
            crop_name_te TEXT,
            crop_name_hi TEXT,
            plant_category TEXT NOT NULL,
            default_moisture_dry REAL,
            default_moisture_wet REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO crops (crop_name, crop_name_te, crop_name_hi, plant_category, default_moisture_dry, default_moisture_wet)
        VALUES
            ('Paddy / Rice', 'వరి', 'धान / चावल', 'cereal', 30.0, 75.0),
            ('Groundnut', 'వేరుశెనగ', 'मूंगफली', 'legume', 20.0, 50.0),
            ('Tomato', 'టమాటా', 'टमाटर', 'vegetable', 25.0, 60.0);

        CREATE TABLE fields (
            field_id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id TEXT UNIQUE,
            field_name TEXT NOT NULL,
            crop_id INTEGER,
            crop_name TEXT NOT NULL,
            crop_variety TEXT,
            plant_category TEXT NOT NULL DEFAULT 'cereal',
            location_name TEXT,
            latitude REAL,
            longitude REAL,
            area REAL,
            area_unit TEXT NOT NULL DEFAULT 'acres',
            planting_date TEXT,
            growth_stage TEXT,
            irrigation_method TEXT,
            soil_type TEXT,
            bulk_density REAL,
            organic_matter_pct REAL,
            cation_exchange_capacity REAL,
            salinity_ec REAL,
            buffering_capacity REAL,
            soil_ph REAL,
            soil_moisture_pct REAL,
            soil_temp_c REAL,
            air_temp_c REAL,
            light_intensity_par REAL,
            moisture_regime TEXT,
            thermal_regime TEXT,
            nitrogen_ppm REAL,
            phosphorus_ppm REAL,
            potassium_ppm REAL,
            nutrient_balance TEXT,
            moisture_limit_dry REAL,
            moisture_limit_wet REAL,
            ph_stress_flag INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE predictions (
            prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            field_id INTEGER NOT NULL,
            predicted_stress INTEGER NOT NULL,
            stress_label TEXT NOT NULL,
            risk_score REAL NOT NULL,
            water_deficit REAL NOT NULL,
            priority_score REAL NOT NULL,
            priority_category TEXT NOT NULL,
            irrigation_rank INTEGER,
            prob_low REAL,
            prob_moderate REAL,
            prob_high REAL,
            recommendation_what TEXT NOT NULL,
            recommendation_why TEXT NOT NULL,
            recommendation_action TEXT NOT NULL,
            irrigation_advice TEXT NOT NULL,
            input_snapshot_json TEXT,
            status TEXT DEFAULT 'completed',
            predicted_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE irrigation_records (
            record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            field_id INTEGER NOT NULL,
            irrigated_at TEXT NOT NULL,
            water_amount REAL,
            water_unit TEXT,
            irrigation_method TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE weather_cache (
            weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
            field_id INTEGER,
            location_name TEXT NOT NULL,
            temperature_c REAL,
            humidity_pct REAL,
            condition_text TEXT,
            condition_code TEXT,
            rain_probability_pct REAL,
            expected_rainfall_mm REAL,
            forecast_json TEXT,
            data_source TEXT NOT NULL,
            fetched_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE app_preferences (
            pref_key TEXT PRIMARY KEY,
            pref_value TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    return conn


SAMPLE_FULL_FIELD = {
    "field_name": "East Paddy Plot",
    "crop_name": "Paddy / Rice",
    "plant_category": "cereal",
    "location_name": "Warangal, Telangana",
    "area": 3.5,
    "area_unit": "acres",
    "growth_stage": "Flowering",
    "irrigation_method": "Canal",
    "soil_type": "Alluvial",
    "bulk_density": 1.32,
    "organic_matter_pct": 2.4,
    "cation_exchange_capacity": 19.5,
    "salinity_ec": 0.7,
    "buffering_capacity": 1.6,
    "soil_ph": 6.7,
    "soil_moisture_pct": 18.0,
    "soil_temp_c": 29.0,
    "air_temp_c": 36.5,
    "light_intensity_par": 920.0,
    "moisture_regime": "dry",
    "thermal_regime": "heat_stress",
    "nitrogen_ppm": 42.0,
    "phosphorus_ppm": 24.0,
    "potassium_ppm": 175.0,
    "nutrient_balance": "optimal",
    "moisture_limit_dry": 30.0,
    "moisture_limit_wet": 75.0,
    "ph_stress_flag": 0,
}


class CropStressAppTests(unittest.TestCase):
    def setUp(self):
        self.sqlite_conn = create_test_sqlite_db()
        self.conn_patch = patch.object(
            database, "get_connection", side_effect=lambda: SQLiteConnAdapter(self.sqlite_conn)
        )
        self.model_patch = patch.object(prediction, "rf_model", StubRandomForest(stress_class=2, probs=(0.05, 0.15, 0.80)))
        self.conn_patch.start()
        self.model_patch.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.conn_patch.stop()
        self.model_patch.stop()
        self.sqlite_conn.close()

    def test_01_empty_database_state(self):
        resp = self.client.get("/api/fields")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["count"], 0)
        self.assertEqual(resp.json()["fields"], [])

    def test_02_create_update_and_multiple_fields(self):
        r1 = self.client.post("/api/fields", json=SAMPLE_FULL_FIELD)
        self.assertEqual(r1.status_code, 201)
        f1 = r1.json()["field"]
        self.assertEqual(f1["field_name"], "East Paddy Plot")

        # Update field
        r_upd = self.client.put(f"/api/fields/{f1['field_id']}", json={"area": 4.0})
        self.assertEqual(r_upd.status_code, 200)
        self.assertEqual(r_upd.json()["field"]["area"], 4.0)

        # Add second field (minimal info to test missing inputs too)
        r2 = self.client.post(
            "/api/fields",
            json={"field_name": "South Groundnut Plot", "crop_name": "Groundnut", "plant_category": "legume"},
        )
        self.assertEqual(r2.status_code, 201)

        listed = self.client.get("/api/fields").json()
        self.assertEqual(listed["count"], 2)

    def test_03_missing_inputs_returns_friendly_422(self):
        r = self.client.post(
            "/api/fields",
            json={"field_name": "Incomplete Field", "crop_name": "Tomato", "plant_category": "vegetable"},
        )
        fid = r.json()["field"]["field_id"]

        pred = self.client.post(f"/api/fields/{fid}/predict", json={})
        self.assertEqual(pred.status_code, 422)
        detail = pred.json()["detail"]
        self.assertIn("missing", detail["message"].lower())
        self.assertIn("soil_moisture_pct", detail["missing_fields"])

    def test_04_prediction_success_history_and_trend(self):
        fid = self.client.post("/api/fields", json=SAMPLE_FULL_FIELD).json()["field"]["field_id"]

        # First prediction: High Concern (stress 2)
        p1 = self.client.post(f"/api/fields/{fid}/predict", json={})
        self.assertEqual(p1.status_code, 200)
        body1 = p1.json()
        self.assertEqual(body1["prediction"]["predicted_stress"], 2)
        self.assertEqual(body1["prediction"]["stress_label"], "High Concern")
        self.assertIn("soil_dry", body1["guidance"]["reason_codes"])

        # With 1 report, trend must be insufficient_data
        hist1 = self.client.get(f"/api/fields/{fid}/predictions").json()
        self.assertEqual(hist1["count"], 1)
        self.assertEqual(hist1["trend"]["trend"], "insufficient_data")

        # Second prediction: Normal (stress 0) -> trend should be improving
        with patch.object(prediction, "rf_model", StubRandomForest(stress_class=0, probs=(0.88, 0.10, 0.02))):
            p2 = self.client.post(
                f"/api/fields/{fid}/predict",
                json={"soil_moisture_pct": 42.0, "moisture_regime": "optimal", "thermal_regime": "optimal"},
            )
            self.assertEqual(p2.status_code, 200)

        hist2 = self.client.get(f"/api/fields/{fid}/predictions").json()
        self.assertEqual(hist2["count"], 2)
        self.assertEqual(hist2["trend"]["trend"], "improving")

    def test_05_irrigation_history_and_weather_unavailable(self):
        fid = self.client.post("/api/fields", json=SAMPLE_FULL_FIELD).json()["field"]["field_id"]

        rec = self.client.post(
            f"/api/fields/{fid}/irrigation-history",
            json={"irrigation_method": "Canal", "notes": "Morning watering"},
        )
        self.assertEqual(rec.status_code, 201)

        hist = self.client.get(f"/api/fields/{fid}/irrigation-history").json()
        self.assertEqual(hist["count"], 1)

        # Dashboard must succeed cleanly even when external weather service is unreachable
        dash = self.client.get(f"/api/fields/{fid}/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertFalse(dash.json()["weather"]["available"])
        self.assertIn("unavailable", dash.json()["weather"]["message"].lower())

    def test_06_model_failure_and_db_unavailable_are_friendly(self):
        fid = self.client.post("/api/fields", json=SAMPLE_FULL_FIELD).json()["field"]["field_id"]

        with patch.object(prediction, "rf_model", None):
            resp = self.client.post(f"/api/fields/{fid}/predict", json={})
            self.assertEqual(resp.status_code, 503)
            self.assertNotIn("Traceback", resp.text)
            self.assertIn("could not prepare", resp.json()["detail"].lower())

        with patch.object(database, "get_connection", side_effect=RuntimeError("MySQL password error")):
            resp_db = self.client.get("/api/fields")
            self.assertEqual(resp_db.status_code, 503)
            self.assertNotIn("password", resp_db.text.lower())
            self.assertIn("temporarily unavailable", resp_db.json()["detail"].lower())

    def test_07_preserved_legacy_endpoints(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertTrue(health.json()["model_loaded"])

        legacy_input = {
            "location_id": "LOC_101",
            **{k: SAMPLE_FULL_FIELD[k] for k in prediction.REQUIRED_MODEL_FEATURES},
        }
        p = self.client.post("/predict", json=legacy_input)
        self.assertEqual(p.status_code, 200)
        self.assertEqual(p.json()["location_id"], "LOC_101")
        self.assertIn("priority_category", p.json())

        rank = self.client.post("/rank-fields", json={"fields": [legacy_input]})
        self.assertEqual(rank.status_code, 200)
        self.assertEqual(rank.json()["fields"][0]["irrigation_rank"], 1)

    def test_08_frontend_serving_and_design_constraints(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        html = home.text.lower()
        self.assertNotIn("password", html)
        self.assertNotIn("sign up", html)
        self.assertNotIn("did you irrigate", html)
        self.assertIn("తెలుగు", home.text)
        self.assertIn("हिन्दी", home.text)

        css = self.client.get("/static/css/styles.css").text.upper()
        for hex_color in ["#202710", "#777B4D", "#B88958", "#662B15", "#511818"]:
            self.assertIn(hex_color, css)

        import re as _re
        irrig_js = _re.sub(r"/\*.*?\*/", "", self.client.get("/static/js/pages/irrigation.js").text, flags=_re.S).lower()
        self.assertNotIn("did you do this", irrig_js)
        self.assertNotIn("did you irrigate", irrig_js)



    def test_09_analysis_endpoint_branding_and_crop_images(self):
        fid = self.client.post("/api/fields", json=SAMPLE_FULL_FIELD).json()["field"]["field_id"]
        res = self.client.get(f"/api/analysis/{fid}")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["field"]["crop_name"], "Paddy / Rice")
        self.assertEqual(body["database_overview"]["table_counts"]["fields"], 1)
        self.assertEqual(body["database_overview"]["table_counts"]["crops"], 3)
        self.assertEqual(len(body["all_fields"]), 1)

        home_html = self.client.get("/").text
        self.assertIn("UrviKaushal", home_html)
        self.assertIn('data-page="analysis"', home_html)
        self.assertIn('id="crop-hero-banner"', home_html)

        for img_name in ("crop_cereal.jpg", "crop_legume.jpg", "crop_vegetable.jpg"):
            r_img = self.client.get(f"/static/images/{img_name}")
            self.assertEqual(r_img.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
