"""
Optional CLI utility to import real field records from agro_environmental_dataset.csv
into the MySQL `fields` table.

Usage:
    python database/import_csv_to_mysql.py --csv path/to/agro_environmental_dataset.csv --limit 5
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# Allow running directly from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import get_connection


CATEGORY_DEFAULT_CROP = {
    "cereal": "Paddy / Rice",
    "legume": "Groundnut",
    "vegetable": "Tomato",
}


def import_csv_rows(csv_path: str, limit: int = 5, location_name: str = "Telangana") -> int:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    df = pd.read_csv(path, nrows=limit)
    if df.empty:
        print("CSV file has no rows to import.")
        return 0

    conn = get_connection()
    cursor = conn.cursor()
    inserted = 0

    query = """
        INSERT IGNORE INTO fields (
            location_id, field_name, crop_name, plant_category, location_name,
            soil_type, bulk_density, organic_matter_pct, cation_exchange_capacity,
            salinity_ec, buffering_capacity, soil_ph, soil_moisture_pct,
            soil_temp_c, air_temp_c, light_intensity_par, moisture_regime,
            thermal_regime, nitrogen_ppm, phosphorus_ppm, potassium_ppm,
            nutrient_balance, moisture_limit_dry, moisture_limit_wet, ph_stress_flag
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
    """

    try:
        for idx, row in df.iterrows():
            loc_id = str(row["location_id"])
            plant_cat = str(row["plant_category"]).strip().lower()
            crop_name = CATEGORY_DEFAULT_CROP.get(plant_cat, plant_cat.title())
            field_name = f"Field {loc_id}"

            values = (
                loc_id,
                field_name,
                crop_name,
                plant_cat,
                location_name,
                str(row["soil_type"]),
                float(row["bulk_density"]),
                float(row["organic_matter_pct"]),
                float(row["cation_exchange_capacity"]),
                float(row["salinity_ec"]),
                float(row["buffering_capacity"]),
                float(row["soil_ph"]),
                float(row["soil_moisture_pct"]),
                float(row["soil_temp_c"]),
                float(row["air_temp_c"]),
                float(row["light_intensity_par"]),
                str(row["moisture_regime"]),
                str(row["thermal_regime"]),
                float(row["nitrogen_ppm"]),
                float(row["phosphorus_ppm"]),
                float(row["potassium_ppm"]),
                str(row["nutrient_balance"]),
                float(row["moisture_limit_dry"]),
                float(row["moisture_limit_wet"]),
                int(row["ph_stress_flag"]),
            )
            cursor.execute(query, values)
            if cursor.rowcount > 0:
                inserted += 1
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return inserted


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import rows from agro_environmental_dataset.csv into MySQL.")
    parser.add_argument("--csv", required=True, help="Path to agro_environmental_dataset.csv")
    parser.add_argument("--limit", type=int, default=5, help="Number of rows to import (default: 5)")
    parser.add_argument("--location", default="Telangana", help="Default location name for imported fields")
    args = parser.parse_args()

    count = import_csv_rows(args.csv, limit=args.limit, location_name=args.location)
    print(f"Imported {count} field record(s) into MySQL.")
