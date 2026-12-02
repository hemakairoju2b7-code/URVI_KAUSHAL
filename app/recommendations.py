"""
Farmer-friendly translation engine.
Converts actual trained model outputs (predicted_stress in {0,1,2},
priority_category in {'Low','Medium','High','Very High'}, water_deficit)
and actual stored field/weather data into calm, practical WHAT / WHY / ACTION
guidance in English, Telugu, and Hindi.

Rules strictly enforced:
- Never expose ML jargon, probabilities, or algorithm names on primary farmer copy.
- Never invent exact water quantities (e.g., liters/mm) not produced by the model.
- Only include WHY reasons that are supported by actual stored field or weather data.
- Never claim disease diagnosis (the model predicts crop stress and irrigation priority).
"""

from typing import Optional


STRESS_TIER_MAP = {
    0: "normal",
    1: "attention",
    2: "high_concern",
}

STRESS_LABELS = {
    0: "Normal",
    1: "Attention",
    2: "High Concern",
}


def build_farmer_guidance(
    predicted_stress: int,
    priority_category: str,
    water_deficit: float,
    field: dict,
    weather: Optional[dict] = None,
) -> dict:
    """
    Build structured, data-grounded guidance for a single prediction.
    Returns both canonical English text (for MySQL storage) and structured
    reason codes so the frontend can render/speak cleanly in English, Telugu, or Hindi.
    """
    stress_int = int(predicted_stress)
    tier = STRESS_TIER_MAP.get(stress_int, "attention")
    stress_label = STRESS_LABELS.get(stress_int, "Attention")
    priority_norm = (priority_category or "Low").strip()

    # Check whether actual weather data predicts rain soon
    rain_expected = False
    high_temp_expected = False
    if weather:
        rain_prob = weather.get("rain_probability_pct")
        rain_mm = weather.get("expected_rainfall_mm")
        temp_c = weather.get("temperature_c")
        if (rain_prob is not None and float(rain_prob) >= 50) or (rain_mm is not None and float(rain_mm) >= 5):
            rain_expected = True
        if temp_c is not None and float(temp_c) >= 36:
            high_temp_expected = True

    # Collect ONLY data-supported reasons
    reasons_en: list[str] = []
    reason_codes: list[str] = []

    soil_moisture = field.get("soil_moisture_pct")
    moisture_dry = field.get("moisture_limit_dry")
    moisture_wet = field.get("moisture_limit_wet")
    moisture_regime = (field.get("moisture_regime") or "").lower()
    thermal_regime = (field.get("thermal_regime") or "").lower()
    nutrient_balance = (field.get("nutrient_balance") or "").lower()
    ph_stress_flag = field.get("ph_stress_flag")

    if soil_moisture is not None and moisture_dry is not None and float(soil_moisture) < float(moisture_dry):
        reasons_en.append("Your field's soil moisture is below the dry limit for this crop.")
        reason_codes.append("soil_dry")
    elif moisture_regime == "dry":
        reasons_en.append("Current field records show dry soil conditions.")
        reason_codes.append("soil_dry")
    elif (soil_moisture is not None and moisture_wet is not None and float(soil_moisture) > float(moisture_wet)) or moisture_regime == "waterlogged":
        reasons_en.append("Current field records show excess water in the soil.")
        reason_codes.append("soil_wet")

    if thermal_regime == "heat_stress" or high_temp_expected:
        reasons_en.append("Warm or hot weather conditions may add stress to the crop.")
        reason_codes.append("high_heat")
    elif thermal_regime == "cold":
        reasons_en.append("Cooler temperatures are recorded for this field.")
        reason_codes.append("cool_temp")

    if nutrient_balance == "deficient":
        reasons_en.append("Stored soil records indicate nutrients may be low.")
        reason_codes.append("nutrients_low")
    elif nutrient_balance == "excessive":
        reasons_en.append("Stored soil records indicate higher than usual nutrient levels.")
        reason_codes.append("nutrients_high")

    if ph_stress_flag == 1:
        reasons_en.append("Soil balance (pH) is outside the comfortable range for this crop.")
        reason_codes.append("ph_stress")

    if rain_expected:
        reasons_en.append("Rain is expected in the weather forecast for your area.")
        reason_codes.append("rain_expected")

    if not reasons_en:
        if stress_int == 0:
            reasons_en.append("Stored soil moisture and field conditions appear within a comfortable range.")
            reason_codes.append("conditions_balanced")
        else:
            reasons_en.append("Combined field and soil readings suggest checking your crop closely.")
            reason_codes.append("combined_field_check")

    # WHAT (Crop Condition)
    if stress_int == 0:
        what_en = "Your crop is doing well today."
        what_code = "crop_normal"
    elif stress_int == 1:
        what_en = "Your crop may need attention today."
        what_code = "crop_attention"
    else:
        what_en = "Your crop shows high concern and needs a close look today."
        what_code = "crop_high_concern"

    # IRRIGATION ADVICE (Never invent exact water quantities!)
    needs_water_strong = priority_norm in ("Very High", "High") or (stress_int == 2 and water_deficit > 0)
    needs_water_check = priority_norm == "Medium" or (water_deficit > 0 and stress_int == 1)

    if "soil_wet" in reason_codes:
        irrigation_code = "avoid_watering_wet"
        irrigation_en = "Do not water right now. Check drainage because the soil already has excess water."
    elif rain_expected and (needs_water_strong or needs_water_check):
        irrigation_code = "rain_expected_check"
        irrigation_en = "Rain is expected. Check the soil and weather forecast before watering."
    elif needs_water_strong:
        irrigation_code = "irrigation_needed"
        irrigation_en = "Irrigation may be needed soon. Check your field soil and plan watering."
    elif needs_water_check:
        irrigation_code = "check_soil_before_watering"
        irrigation_en = "Check the soil by hand before watering to see if the field feels dry."
    else:
        irrigation_code = "watering_not_needed"
        irrigation_en = "Watering may not be necessary right now. Continue regular field checks."

    # ACTION (Clear practical next step)
    if stress_int == 2:
        if rain_expected:
            action_code = "inspect_and_check_rain"
            action_en = "Walk through your field today to check plant leaves and soil, and watch the rain forecast before watering."
        elif "soil_wet" in reason_codes:
            action_code = "inspect_drainage"
            action_en = "Inspect your field today and ensure extra water can drain away from the roots."
        else:
            action_code = "inspect_and_water"
            action_en = "Inspect your field today, check soil dryness near the roots, and arrange watering if the soil feels dry."
    elif stress_int == 1:
        action_code = "check_field_and_soil"
        action_en = "Check your field today and feel the soil before deciding whether to water."
    else:
        action_code = "continue_regular_care"
        action_en = "No urgent step is needed today. Continue your regular field care and check again in a couple of days."

    return {
        "stress_tier": tier,
        "stress_label": stress_label,
        "what_code": what_code,
        "reason_codes": reason_codes,
        "action_code": action_code,
        "irrigation_code": irrigation_code,
        "recommendation_what": what_en,
        "recommendation_why": " ".join(reasons_en),
        "recommendation_action": action_en,
        "irrigation_advice": irrigation_en,
        "rain_expected": rain_expected,
    }


def compute_history_trend(predictions: list[dict]) -> dict:
    """
    Determine crop progress strictly from actual recorded predictions.
    Returns 'insufficient_data' if fewer than 2 predictions exist.
    """
    if not predictions or len(predictions) < 2:
        return {
            "trend": "insufficient_data",
            "message": "More field reports are needed to show how your crop is changing over time.",
            "compared_count": len(predictions) if predictions else 0,
        }

    latest = predictions[0]
    previous = predictions[1]
    latest_stress = int(latest["predicted_stress"])
    prev_stress = int(previous["predicted_stress"])
    latest_priority = float(latest.get("priority_score", 0))
    prev_priority = float(previous.get("priority_score", 0))

    if latest_stress < prev_stress or (latest_stress == prev_stress and latest_priority <= prev_priority - 5):
        return {
            "trend": "improving",
            "message": "Your field's recorded condition has improved compared to the previous report.",
            "compared_count": len(predictions),
        }
    if latest_stress > prev_stress or (latest_stress == prev_stress and latest_priority >= prev_priority + 5):
        return {
            "trend": "needs_attention",
            "message": "Your field's recorded condition needs closer attention than in the previous report.",
            "compared_count": len(predictions),
        }
    return {
        "trend": "stable",
        "message": "Your field's recorded condition is steady compared to the previous report.",
        "compared_count": len(predictions),
    }
