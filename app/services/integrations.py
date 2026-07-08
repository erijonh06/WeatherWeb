"""
Section 2.2 - additional API integration, beyond the core weather call.

- Google Maps: builds a maps link + embeddable URL from coordinates.
  No API key required for a plain maps.google.com link; if the user sets
  GOOGLE_MAPS_EMBED_API_KEY we also return a proper <iframe> embed URL.
- YouTube: if YOUTUBE_API_KEY is configured, searches YouTube Data API v3
  for videos about the resolved location. Skipped gracefully otherwise.
- Air Quality: Open-Meteo's free Air Quality API (no key needed) - a
  second, independent third-party API call, used here as the "be
  creative" extra integration.
"""
import os
import httpx

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
GOOGLE_MAPS_EMBED_API_KEY = os.getenv("GOOGLE_MAPS_EMBED_API_KEY")

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


def google_maps_links(latitude: float, longitude: float) -> dict:
    result = {
        "map_link": f"https://www.google.com/maps?q={latitude},{longitude}",
    }
    if GOOGLE_MAPS_EMBED_API_KEY:
        result["embed_url"] = (
            f"https://www.google.com/maps/embed/v1/view?key={GOOGLE_MAPS_EMBED_API_KEY}"
            f"&center={latitude},{longitude}&zoom=11"
        )
    return result


async def youtube_videos(location_name: str, max_results: int = 5) -> list[dict]:
    if not YOUTUBE_API_KEY:
        return []
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(
                YOUTUBE_SEARCH_URL,
                params={
                    "key": YOUTUBE_API_KEY,
                    "q": f"{location_name} travel guide",
                    "part": "snippet",
                    "type": "video",
                    "maxResults": max_results,
                },
            )
            resp.raise_for_status()
        except httpx.HTTPError:
            return []

        items = resp.json().get("items", [])
        return [
            {
                "title": i["snippet"]["title"],
                "channel": i["snippet"]["channelTitle"],
                "video_url": f"https://www.youtube.com/watch?v={i['id']['videoId']}",
                "thumbnail": i["snippet"]["thumbnails"]["default"]["url"],
            }
            for i in items
            if i.get("id", {}).get("videoId")
        ]


async def air_quality(latitude: float, longitude: float) -> dict | None:
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(
                AIR_QUALITY_URL,
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "us_aqi,pm2_5,pm10",
                },
            )
            resp.raise_for_status()
        except httpx.HTTPError:
            return None

        current = resp.json().get("current", {})
        if not current:
            return None
        return {
            "us_aqi": current.get("us_aqi"),
            "pm2_5": current.get("pm2_5"),
            "pm10": current.get("pm10"),
        }
