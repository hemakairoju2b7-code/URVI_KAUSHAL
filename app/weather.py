"""
Optional weather service integration (Open-Meteo or OpenWeatherMap).
- Uses field location already stored in MySQL.
- Respects timeouts and handles external failures gracefully.
- Caches responses in MySQL `weather_cache` with last-updated timestamp.
- NEVER fabricates weather data when the service is unavailable.
"""

from datetime import datetime, timedelta
import logging
from typing import Optional

import httpx

from app.config import settings
from app import database

logger = logging.getLogger(__name__)

# WMO weather interpretation codes -> simple farmer-friendly descriptions
WMO_WEATHER_MAP = {
    0: ("Clear sky", "clear"),
    1: ("Mostly clear", "clear"),
    2: ("Partly cloudy", "partly_cloudy"),
    3: ("Cloudy", "cloudy"),
    45: ("Foggy", "cloudy"),
    48: ("Foggy", "cloudy"),
    51: ("Light drizzle", "rain"),
    53: ("Light rain", "rain"),
    55: ("Steady drizzle", "rain"),
    61: ("Light rain", "rain"),
    63: ("Moderate rain", "rain"),
    65: ("Heavy rain", "heavy_rain"),
    80: ("Rain showers", "rain"),
    81: ("Moderate showers", "rain"),
    82: ("Heavy showers", "heavy_rain"),
    95: ("Thunderstorm", "storm"),
    96: ("Thunderstorm with hail", "storm"),
    99: ("Severe thunderstorm", "storm"),
}


def build_weather_advice(weather: dict) -> dict:
    """Generate short farming advice strictly from real weather data."""
    rain_prob = weather.get("rain_probability_pct")
    rain_mm = weather.get("expected_rainfall_mm")
    temp_c = weather.get("temperature_c")
    forecast = weather.get("forecast") or weather.get("forecast_json") or []

    tomorrow_rain = False
    if isinstance(forecast, list) and len(forecast) > 1:
        t_prob = forecast[1].get("rain_probability_pct")
        t_mm = forecast[1].get("expected_rainfall_mm")
        if (t_prob is not None and float(t_prob) >= 50) or (t_mm is not None and float(t_mm) >= 5):
            tomorrow_rain = True

    if (rain_prob is not None and float(rain_prob) >= 50) or (rain_mm is not None and float(rain_mm) >= 5):
        return {
            "advice_code": "rain_today",
            "advice_text": "Rain is expected today. Check your field and forecast before watering.",
        }
    if tomorrow_rain:
        return {
            "advice_code": "rain_tomorrow",
            "advice_text": "Rain may occur tomorrow. Check before irrigating.",
        }
    if temp_c is not None and float(temp_c) >= 36:
        return {
            "advice_code": "high_temp",
            "advice_text": "High temperatures are expected. Monitor your crop for dryness.",
        }
    return {
        "advice_code": "no_rain_expected",
        "advice_text": "No significant rainfall is expected in the current forecast.",
    }


def _geocode_location_open_meteo(location_name: str, timeout: float) -> Optional[tuple[float, float, str]]:
    url = "https://geocoding-api.open-meteo.com/v1/search"
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(url, params={"name": location_name, "count": 1, "language": "en", "format": "json"})
        resp.raise_for_status()
        payload = resp.json()
        results = payload.get("results") or []
        if not results:
            return None
        first = results[0]
        resolved_name = ", ".join(p for p in [first.get("name"), first.get("admin1")] if p)
        return float(first["latitude"]), float(first["longitude"]), resolved_name or location_name


def _fetch_open_meteo(lat: float, lon: float, location_name: str, timeout: float) -> dict:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,weather_code,precipitation",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
        "forecast_days": 5,
        "timezone": "auto",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    current = data.get("current", {})
    daily = data.get("daily", {})

    wmo_code = int(current.get("weather_code", 0))
    cond_text, cond_code = WMO_WEATHER_MAP.get(wmo_code, ("Partly cloudy", "partly_cloudy"))

    dates = daily.get("time", [])
    max_temps = daily.get("temperature_2m_max", [])
    min_temps = daily.get("temperature_2m_min", [])
    rain_sums = daily.get("precipitation_sum", [])
    rain_probs = daily.get("precipitation_probability_max", [])
    day_codes = daily.get("weather_code", [])

    forecast_days = []
    for i in range(len(dates)):
        dc = int(day_codes[i]) if i < len(day_codes) else 0
        d_text, d_icon = WMO_WEATHER_MAP.get(dc, ("Partly cloudy", "partly_cloudy"))
        forecast_days.append(
            {
                "date": dates[i],
                "temp_max_c": max_temps[i] if i < len(max_temps) else None,
                "temp_min_c": min_temps[i] if i < len(min_temps) else None,
                "expected_rainfall_mm": rain_sums[i] if i < len(rain_sums) else None,
                "rain_probability_pct": rain_probs[i] if i < len(rain_probs) else None,
                "condition_text": d_text,
                "condition_code": d_icon,
            }
        )

    today_rain_prob = rain_probs[0] if rain_probs else None
    today_rain_mm = rain_sums[0] if rain_sums else current.get("precipitation")

    return {
        "location_name": location_name,
        "temperature_c": current.get("temperature_2m"),
        "humidity_pct": current.get("relative_humidity_2m"),
        "condition_text": cond_text,
        "condition_code": cond_code,
        "rain_probability_pct": today_rain_prob,
        "expected_rainfall_mm": today_rain_mm,
        "forecast": forecast_days,
        "data_source": "open-meteo",
        "fetched_at": datetime.now().isoformat(),
    }


def _fetch_openweathermap(location_name: str, lat: Optional[float], lon: Optional[float], timeout: float) -> dict:
    if not settings.WEATHER_API_KEY:
        raise RuntimeError("WEATHER_API_KEY is not configured.")
    params = {"appid": settings.WEATHER_API_KEY, "units": "metric"}
    if lat is not None and lon is not None:
        params["lat"] = lat
        params["lon"] = lon
    else:
        params["q"] = location_name

    with httpx.Client(timeout=timeout) as client:
        cur_resp = client.get("https://api.openweathermap.org/data/2.5/weather", params=params)
        cur_resp.raise_for_status()
        cur = cur_resp.json()

        fc_resp = client.get("https://api.openweathermap.org/data/2.5/forecast", params=params)
        fc_resp.raise_for_status()
        fc = fc_resp.json()

    weather_main = (cur.get("weather") or [{}])[0]
    desc = (weather_main.get("description") or "Clear").capitalize()
    main_cat = (weather_main.get("main") or "").lower()
    cond_code = "rain" if "rain" in main_cat else ("storm" if "thunder" in main_cat else ("cloudy" if "cloud" in main_cat else "clear"))

    # Group 3-hour entries by date
    by_day: dict[str, dict] = {}
    for entry in fc.get("list", []):
        day_str = entry["dt_txt"][:10]
        temp = entry.get("main", {}).get("temp")
        pop = round(float(entry.get("pop", 0)) * 100, 1)
        rain_3h = float((entry.get("rain") or {}).get("3h", 0))
        if day_str not in by_day:
            by_day[day_str] = {
                "date": day_str,
                "temp_max_c": temp,
                "temp_min_c": temp,
                "rain_probability_pct": pop,
                "expected_rainfall_mm": rain_3h,
                "condition_text": (entry.get("weather") or [{}])[0].get("main", "Clear"),
                "condition_code": cond_code,
            }
        else:
            d = by_day[day_str]
            if temp is not None:
                d["temp_max_c"] = max(d["temp_max_c"], temp)
                d["temp_min_c"] = min(d["temp_min_c"], temp)
            d["rain_probability_pct"] = max(d["rain_probability_pct"], pop)
            d["expected_rainfall_mm"] = round(d["expected_rainfall_mm"] + rain_3h, 2)

    forecast_days = list(by_day.values())[:5]
    return {
        "location_name": cur.get("name") or location_name,
        "temperature_c": cur.get("main", {}).get("temp"),
        "humidity_pct": cur.get("main", {}).get("humidity"),
        "condition_text": desc,
        "condition_code": cond_code,
        "rain_probability_pct": forecast_days[0]["rain_probability_pct"] if forecast_days else None,
        "expected_rainfall_mm": forecast_days[0]["expected_rainfall_mm"] if forecast_days else None,
        "forecast": forecast_days,
        "data_source": "openweathermap",
        "fetched_at": datetime.now().isoformat(),
    }


def get_weather_for_field(field: dict, force_refresh: bool = False) -> dict:
    """
    Retrieve real weather data for a field using cached MySQL records when fresh,
    or fetching from the configured weather provider. Never fabricates data.
    """
    field_id = field.get("field_id")
    location_name = field.get("location_name")
    lat = field.get("latitude")
    lon = field.get("longitude")

    cached = None
    if field_id is not None:
        try:
            cached = database.get_latest_weather_cache(field_id)
        except Exception as exc:
            logger.warning("Could not read weather cache: %s", exc)

    if cached and not force_refresh:
        fetched_str = cached.get("fetched_at")
        try:
            fetched_dt = datetime.fromisoformat(str(fetched_str))
            if datetime.now() - fetched_dt < timedelta(minutes=settings.WEATHER_CACHE_MINUTES):
                cached["forecast"] = cached.get("forecast_json") or []
                advice = build_weather_advice(cached)
                return {
                    "available": True,
                    "cached": True,
                    "stale": False,
                    **cached,
                    **advice,
                }
        except Exception:
            pass

    if not location_name and (lat is None or lon is None):
        return {
            "available": False,
            "message": "Weather information is currently unavailable because no field location is saved yet.",
        }

    try:
        timeout = settings.WEATHER_TIMEOUT_SECONDS
        if settings.WEATHER_PROVIDER == "openweathermap" and settings.WEATHER_API_KEY:
            fresh = _fetch_openweathermap(location_name or "", lat, lon, timeout)
        else:
            if lat is None or lon is None:
                geo = _geocode_location_open_meteo(location_name, timeout)
                if geo is None:
                    raise ValueError("Location could not be found.")
                lat, lon, resolved_name = geo
            else:
                resolved_name = location_name or f"{lat}, {lon}"
            fresh = _fetch_open_meteo(float(lat), float(lon), resolved_name, timeout)

        if field_id is not None:
            try:
                saved = database.save_weather_cache(field_id, fresh)
                fresh["fetched_at"] = saved.get("fetched_at", fresh["fetched_at"])
            except Exception as exc:
                logger.warning("Could not save weather cache: %s", exc)

        advice = build_weather_advice(fresh)
        return {
            "available": True,
            "cached": False,
            "stale": False,
            **fresh,
            **advice,
        }
    except Exception as exc:
        logger.warning("Weather provider unavailable: %s", exc)
        # If we have older cached weather in MySQL, return it clearly marked as stale
        if cached:
            cached["forecast"] = cached.get("forecast_json") or []
            advice = build_weather_advice(cached)
            return {
                "available": True,
                "cached": True,
                "stale": True,
                "stale_notice": "Showing the last saved weather update because live weather could not be reached.",
                **cached,
                **advice,
            }
        return {
            "available": False,
            "message": "Weather information is currently unavailable.",
        }
