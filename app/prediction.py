"""
Existing trained model integration.
Preserves the original Random Forest model loading, feature preprocessing,
categorical encoding, and prediction interface without modifying or retraining
any trained model artifacts.
"""

import logging
import pickle
from pathlib import Path

import pandas as pd

try:
    import joblib
except ImportError:
    joblib = None

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"

categorical_col = [
    "soil_type",
    "moisture_regime",
    "thermal_regime",
    "nutrient_balance",
    "plant_category",
]

REQUIRED_MODEL_FEATURES = [
    "soil_type",
    "bulk_density",
    "organic_matter_pct",
    "cation_exchange_capacity",
    "salinity_ec",
    "buffering_capacity",
    "soil_ph",
    "soil_moisture_pct",
    "soil_temp_c",
    "air_temp_c",
    "light_intensity_par",
    "moisture_regime",
    "thermal_regime",
    "nitrogen_ppm",
    "phosphorus_ppm",
    "potassium_ppm",
    "nutrient_balance",
    "plant_category",
    "moisture_limit_dry",
    "moisture_limit_wet",
    "ph_stress_flag",
]


def _load_artifact(filename: str):
    path = MODEL_DIR / filename
    if not path.exists():
        logger.warning("Model artifact not found: %s", path)
        return None
    if joblib is not None:
        return joblib.load(path)
    with open(path, "rb") as f:
        return pickle.load(f)


def _safe_load_all():
    model = None
    features = None
    labels = None
    categories = None

    try:
        model = _load_artifact("irrigation_model.pkl")
    except Exception as exc:
        logger.error("Could not load irrigation_model.pkl: %s", exc)

    try:
        features = _load_artifact("feature_columns.pkl")
    except Exception as exc:
        logger.error("Could not load feature_columns.pkl: %s", exc)

    try:
        labels = _load_artifact("class_labels.pkl")
    except Exception as exc:
        logger.error("Could not load class_labels.pkl: %s", exc)

    try:
        categories = _load_artifact("categorical_categories.pkl")
    except Exception as exc:
        logger.error("Could not load categorical_categories.pkl: %s", exc)

    return model, features, labels, categories


rf_model, feature_columns, class_labels, categorical_categories = _safe_load_all()


def get_allowed_categories() -> dict:
    """Return allowed categorical values from categorical_categories.pkl."""
    if categorical_categories is not None:
        return categorical_categories
    return {
        "soil_type": ["Alluvial", "Chalky", "Clayey", "Laterite", "Loamy", "Peaty", "Saline", "Sandy", "Silty"],
        "moisture_regime": ["dry", "optimal", "waterlogged"],
        "thermal_regime": ["cold", "heat_stress", "optimal"],
        "nutrient_balance": ["deficient", "excessive", "optimal"],
        "plant_category": ["cereal", "legume", "vegetable"],
    }


def prepare_input(fields):
    """
    Preserved original preprocessing pipeline:
    Validates categorical columns against categorical_categories.pkl,
    applies pd.Categorical + pd.get_dummies(drop_first=True), and reindexes
    to feature_columns.pkl.
    """
    if feature_columns is None or categorical_categories is None:
        raise RuntimeError("Model metadata files are not loaded.")

    data = pd.DataFrame(fields)
    location_ids = data["location_id"].tolist()
    X = data.drop(columns=["location_id"])

    for col in categorical_col:
        allowed_categories = categorical_categories[col]
        unknown_values = set(X[col].dropna()) - set(allowed_categories)
        if unknown_values:
            raise ValueError(
                f"Unknown value(s) for {col}: {unknown_values}. "
                f"Allowed values: {allowed_categories}"
            )
        X[col] = pd.Categorical(X[col], categories=allowed_categories)

    X = pd.get_dummies(X, columns=categorical_col, drop_first=True)
    X = X.reindex(columns=feature_columns, fill_value=0)
    return X, location_ids


def predict_stress(X):
    """Run predictions using the existing trained Random Forest model."""
    if rf_model is None:
        raise RuntimeError("Trained prediction model is not loaded.")
    predictions = rf_model.predict(X)
    probabilities = rf_model.predict_proba(X)
    return predictions, probabilities
