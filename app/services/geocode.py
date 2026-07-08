"""
Resolves whatever the user typed (zip/postal code, city, town, landmark,
or raw GPS coordinates) into a concrete latitude/longitude + display name.

Uses Open-Meteo's free Geocoding API (no API key required) for fuzzy
name matching, and a simple regex for direct "lat,lon" input.
"""
import re
import httpx
from fastapi import HTTPException

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

COORD_PATTERN = re.compile(
    r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*$"
)


class ResolvedLocation:
    def __init__(self, name: str, latitude: float, longitude: float, country: str | None = None):
        self.name = name
        self.latitude = latitude
        self.longitude = longitude
        self.country = country


async def resolve_location(raw_location: str) -> ResolvedLocation:
    """
    Validate that a location "really exists" (per assessment requirement)
    by either:
      1. Parsing it as literal GPS coordinates ("42.36, -71.06") and range
         checking them, or
      2. Fuzzy-matching it against Open-Meteo's worldwide geocoding
         database (handles zip/postal codes, city/town names, and many
         well-known landmarks that double as place names).
    Raises HTTPException(422) if nothing plausible is found.
    """
    raw_location = raw_location.strip()

    coord_match = COORD_PATTERN.match(raw_location)
    if coord_match:
        lat, lon = float(coord_match.group(1)), float(coord_match.group(2))
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            raise HTTPException(
                status_code=422,
                detail=f"Coordinates out of range: latitude must be [-90, 90], longitude [-180, 180]",
            )
        return ResolvedLocation(name=f"{lat:.4f}, {lon:.4f}", latitude=lat, longitude=lon)

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(
                GEOCODE_URL,
                params={"name": raw_location, "count": 1, "language": "en", "format": "json"},
            )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"Geocoding service unavailable: {e}")

        data = resp.json()
        results = data.get("results")
        if not results:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Could not find a location matching '{raw_location}'. "
                    "Try a city name, postal code, or 'lat,lon' coordinates."
                ),
            )

        top = results[0]
        name_parts = [top.get("name")]
        if top.get("admin1") and top.get("admin1") != top.get("name"):
            name_parts.append(top["admin1"])
        if top.get("country"):
            name_parts.append(top["country"])

        return ResolvedLocation(
            name=", ".join([p for p in name_parts if p]),
            latitude=top["latitude"],
            longitude=top["longitude"],
            country=top.get("country"),
        )
