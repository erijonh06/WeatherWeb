"""
Fetches daily temperature data for a lat/lon + date range using Open-Meteo
(free, no API key required):
  - Forecast API for today / the future (supports up to 16 days ahead)
  - Archive API for historical dates (data back to 1940)
A range that spans both past and future/today is split into two calls
and stitched together.
"""
from datetime import date, timedelta
import httpx
from fastapi import HTTPException

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

MAX_RANGE_DAYS = 92          # keep responses/records reasonably sized
MAX_FORECAST_DAYS_AHEAD = 16  # Open-Meteo forecast horizon
EARLIEST_HISTORICAL_DATE = date(1940, 1, 1)


def validate_date_range(start: date, end: date) -> None:
    if end < start:
        raise HTTPException(status_code=422, detail="end_date must be on or after start_date")

    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise HTTPException(
            status_code=422,
            detail=f"Date range too large: max {MAX_RANGE_DAYS} days per request",
        )

    if start < EARLIEST_HISTORICAL_DATE:
        raise HTTPException(
            status_code=422,
            detail=f"start_date cannot be before {EARLIEST_HISTORICAL_DATE.isoformat()} (no historical data)",
        )

    furthest_allowed = date.today() + timedelta(days=MAX_FORECAST_DAYS_AHEAD)
    if end > furthest_allowed:
        raise HTTPException(
            status_code=422,
            detail=f"end_date cannot be more than {MAX_FORECAST_DAYS_AHEAD} days in the future "
                   f"(latest supported: {furthest_allowed.isoformat()})",
        )


async def fetch_daily_temperatures(latitude: float, longitude: float, start: date, end: date) -> list[dict]:
    """Returns a list of {date, temp_max_c, temp_min_c, temp_mean_c} dicts."""
    validate_date_range(start, end)

    today = date.today()
    daily: dict[str, dict] = {}

    async with httpx.AsyncClient(timeout=15) as client:
        # Historical portion
        if start < today:
            hist_end = min(end, today - timedelta(days=1))
            if start <= hist_end:
                await _fetch_range(client, ARCHIVE_URL, latitude, longitude, start, hist_end, daily)

        # Forecast/current portion (today .. future), Open-Meteo forecast API
        # also happily returns "past_days" but we only need it if range includes today or later
        if end >= today:
            fc_start = max(start, today)
            await _fetch_range(client, FORECAST_URL, latitude, longitude, fc_start, end, daily)

    if not daily:
        raise HTTPException(status_code=502, detail="No weather data returned for the given range")

    return [daily[d] for d in sorted(daily.keys())]


async def _fetch_range(client, url, lat, lon, start, end, out: dict):
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean",
        "timezone": "auto",
    }
    try:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather provider error: {e}")

    body = resp.json()
    daily = body.get("daily", {})
    dates = daily.get("time", [])
    tmax = daily.get("temperature_2m_max", [])
    tmin = daily.get("temperature_2m_min", [])
    tmean = daily.get("temperature_2m_mean", [])

    for i, d in enumerate(dates):
        out[d] = {
            "date": d,
            "temp_max_c": tmax[i] if i < len(tmax) else None,
            "temp_min_c": tmin[i] if i < len(tmin) else None,
            "temp_mean_c": tmean[i] if i < len(tmean) else None,
        }
