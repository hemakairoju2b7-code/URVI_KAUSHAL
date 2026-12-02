"""
Preserved original irrigation priority ranking logic.
"""

import numpy as np


def calculate_risk_score(probabilities, classes):
    severity = {
        0: 0,
        1: 1,
        2: 2,
    }
    class_scores = np.array([severity[int(c)] for c in classes])
    risk_score = (np.dot(probabilities, class_scores) / 2) * 100
    return risk_score


def calculate_water_deficit(soil_moisture, moisture_limit_dry):
    if moisture_limit_dry <= 0:
        raise ValueError("moisture_limit_dry must be greater than zero")
    water_deficit = max(0, (moisture_limit_dry - soil_moisture) / moisture_limit_dry)
    return water_deficit


def get_priority_category(score):
    if score >= 60:
        return "Very High"
    elif score >= 35:
        return "High"
    elif score >= 15:
        return "Medium"
    else:
        return "Low"


def create_ranking(fields, predictions, probabilities, classes):
    risk_scores = calculate_risk_score(probabilities, classes)
    results = []

    for i, field in enumerate(fields):
        water_deficit = calculate_water_deficit(
            field["soil_moisture_pct"],
            field["moisture_limit_dry"],
        )
        priority_score = risk_scores[i] * water_deficit
        results.append(
            {
                "location_id": field["location_id"],
                "predicted_stress": int(predictions[i]),
                "soil_moisture_pct": field["soil_moisture_pct"],
                "moisture_limit_dry": field["moisture_limit_dry"],
                "risk_score": round(float(risk_scores[i]), 2),
                "water_deficit": round(float(water_deficit), 4),
                "priority_score": round(float(priority_score), 2),
                "priority_category": get_priority_category(priority_score),
            }
        )

    results = sorted(
        results,
        key=lambda x: (x["priority_score"], x["risk_score"]),
        reverse=True,
    )

    for i, field in enumerate(results):
        field["irrigation_rank"] = i + 1

    return results
