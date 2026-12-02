-- ============================================================================
-- Crop Stress and Irrigation Assistant — MySQL Relational Schema
-- Database: crop_stress_db (configurable via DB_NAME environment variable)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS crop_stress_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE crop_stress_db;

-- ----------------------------------------------------------------------------
-- 1. CROPS REFERENCE CATALOG
-- Stores crop names (English, Telugu, Hindi) and their plant_category mapping
-- aligned with the trained model's allowed plant_category values:
-- ('cereal', 'legume', 'vegetable').
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS crops (
    crop_id INT AUTO_INCREMENT PRIMARY KEY,
    crop_name VARCHAR(100) NOT NULL UNIQUE,
    crop_name_te VARCHAR(120) NULL,
    crop_name_hi VARCHAR(120) NULL,
    plant_category ENUM('cereal', 'legume', 'vegetable') NOT NULL,
    default_moisture_dry DOUBLE NULL,
    default_moisture_wet DOUBLE NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Standard crop catalog options (reference lookup only — not farmer field records)
INSERT IGNORE INTO crops (crop_name, crop_name_te, crop_name_hi, plant_category, default_moisture_dry, default_moisture_wet) VALUES
    ('Paddy / Rice',     'వరి',        'धान / चावल',    'cereal',    30.0, 75.0),
    ('Maize / Corn',     'మొక్కజొన్న',  'मक्का',          'cereal',    22.0, 55.0),
    ('Wheat',            'గోధుమ',      'गेहूँ',          'cereal',    20.0, 50.0),
    ('Jowar / Sorghum',  'జొన్న',       'ज्वार',          'cereal',    18.0, 48.0),
    ('Groundnut',        'వేరుశెనగ',    'मूंगफली',        'legume',    20.0, 50.0),
    ('Red Gram / Tur',   'కందులు',      'अरहर / तूर',     'legume',    18.0, 48.0),
    ('Bengal Gram',      'శనగలు',       'चना',            'legume',    18.0, 46.0),
    ('Green Gram',       'పెసలు',       'मूंग',           'legume',    20.0, 48.0),
    ('Tomato',           'టమాటా',      'टमाटर',          'vegetable', 25.0, 60.0),
    ('Chilli',           'మిరప',        'मिर्च',          'vegetable', 24.0, 58.0),
    ('Onion',            'ఉల్లిపాయ',    'प्याज',          'vegetable', 24.0, 55.0),
    ('Brinjal',          'వంకాయ',       'बैंगन',          'vegetable', 25.0, 60.0);

-- ----------------------------------------------------------------------------
-- 2. FIELDS TABLE
-- Stores farmer field metadata alongside the environmental and soil inputs
-- required by the existing trained Random Forest model.
-- Starts empty — no fake farmer fields are inserted automatically.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fields (
    field_id INT AUTO_INCREMENT PRIMARY KEY,
    location_id VARCHAR(64) NULL UNIQUE,
    field_name VARCHAR(120) NOT NULL,
    crop_id INT NULL,
    crop_name VARCHAR(100) NOT NULL,
    crop_variety VARCHAR(100) NULL,
    plant_category ENUM('cereal', 'legume', 'vegetable') NOT NULL DEFAULT 'cereal',
    location_name VARCHAR(160) NULL,
    latitude DECIMAL(9, 6) NULL,
    longitude DECIMAL(9, 6) NULL,
    area DECIMAL(10, 2) NULL,
    area_unit VARCHAR(24) NOT NULL DEFAULT 'acres',
    planting_date DATE NULL,
    growth_stage VARCHAR(64) NULL,
    irrigation_method VARCHAR(64) NULL,

    -- Exact feature columns expected by the trained Random Forest model
    soil_type VARCHAR(32) NULL,
    bulk_density DOUBLE NULL,
    organic_matter_pct DOUBLE NULL,
    cation_exchange_capacity DOUBLE NULL,
    salinity_ec DOUBLE NULL,
    buffering_capacity DOUBLE NULL,
    soil_ph DOUBLE NULL,
    soil_moisture_pct DOUBLE NULL,
    soil_temp_c DOUBLE NULL,
    air_temp_c DOUBLE NULL,
    light_intensity_par DOUBLE NULL,
    moisture_regime VARCHAR(32) NULL,
    thermal_regime VARCHAR(32) NULL,
    nitrogen_ppm DOUBLE NULL,
    phosphorus_ppm DOUBLE NULL,
    potassium_ppm DOUBLE NULL,
    nutrient_balance VARCHAR(32) NULL,
    moisture_limit_dry DOUBLE NULL,
    moisture_limit_wet DOUBLE NULL,
    ph_stress_flag TINYINT NULL,

    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_fields_crop FOREIGN KEY (crop_id) REFERENCES crops(crop_id) ON DELETE SET NULL,
    INDEX idx_fields_crop (crop_name),
    INDEX idx_fields_location (location_name),
    INDEX idx_fields_updated (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. PREDICTIONS HISTORY TABLE
-- Stores every prediction produced by the existing trained model, together
-- with the farmer-friendly explanation and input snapshot.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS predictions (
    prediction_id INT AUTO_INCREMENT PRIMARY KEY,
    field_id INT NOT NULL,
    predicted_stress TINYINT NOT NULL,
    stress_label VARCHAR(32) NOT NULL,
    risk_score DECIMAL(6, 2) NOT NULL,
    water_deficit DECIMAL(8, 4) NOT NULL,
    priority_score DECIMAL(8, 2) NOT NULL,
    priority_category VARCHAR(32) NOT NULL,
    irrigation_rank INT NULL,
    prob_low DECIMAL(6, 4) NULL,
    prob_moderate DECIMAL(6, 4) NULL,
    prob_high DECIMAL(6, 4) NULL,
    recommendation_what TEXT NOT NULL,
    recommendation_why TEXT NOT NULL,
    recommendation_action TEXT NOT NULL,
    irrigation_advice TEXT NOT NULL,
    input_snapshot_json JSON NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'completed',
    predicted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_predictions_field FOREIGN KEY (field_id) REFERENCES fields(field_id) ON DELETE CASCADE,
    INDEX idx_predictions_field_date (field_id, predicted_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. IRRIGATION HISTORY TABLE
-- Displays historical irrigation records when present in the database.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS irrigation_records (
    record_id INT AUTO_INCREMENT PRIMARY KEY,
    field_id INT NOT NULL,
    irrigated_at DATETIME NOT NULL,
    water_amount DECIMAL(10, 2) NULL,
    water_unit VARCHAR(32) NULL,
    irrigation_method VARCHAR(64) NULL,
    notes TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_irrigation_field FOREIGN KEY (field_id) REFERENCES fields(field_id) ON DELETE CASCADE,
    INDEX idx_irrigation_field_date (field_id, irrigated_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. WEATHER CACHE TABLE
-- Stores retrieved weather data per field/location with last-updated time.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS weather_cache (
    weather_id INT AUTO_INCREMENT PRIMARY KEY,
    field_id INT NULL,
    location_name VARCHAR(160) NOT NULL,
    temperature_c DECIMAL(5, 2) NULL,
    humidity_pct DECIMAL(5, 2) NULL,
    condition_text VARCHAR(100) NULL,
    condition_code VARCHAR(32) NULL,
    rain_probability_pct DECIMAL(5, 2) NULL,
    expected_rainfall_mm DECIMAL(6, 2) NULL,
    forecast_json JSON NULL,
    data_source VARCHAR(64) NOT NULL,
    fetched_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_weather_field FOREIGN KEY (field_id) REFERENCES fields(field_id) ON DELETE CASCADE,
    INDEX idx_weather_field_fetched (field_id, fetched_at DESC),
    INDEX idx_weather_location (location_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. APPLICATION PREFERENCES TABLE
-- Stores simple preferences such as selected language (en / te / hi).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS app_preferences (
    pref_key VARCHAR(64) PRIMARY KEY,
    pref_value VARCHAR(255) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
