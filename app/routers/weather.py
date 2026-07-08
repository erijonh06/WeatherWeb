import json
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import WeatherRecord
from ..schemas import WeatherRecordCreate, WeatherRecordUpdate, WeatherRecordOut
from ..services.geocode import resolve_location
from ..services.weather_api import fetch_daily_temperatures, validate_date_range
from ..services import integrations
from ..services.export import EXPORTERS

router = APIRouter(prefix="/api/weather-records", tags=["weather-records"])


def _record_to_dict(rec: WeatherRecord) -> dict:
    return {
        "id": rec.id,
        "location_query": rec.location_query,
        "resolved_name": rec.resolved_name,
        "country": rec.country,
        "latitude": rec.latitude,
        "longitude": rec.longitude,
        "start_date": rec.start_date,
        "end_date": rec.end_date,
        "daily_weather": json.loads(rec.daily_weather_json),
        "notes": rec.notes or "",
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


# ---------- CREATE ----------
@router.post("", response_model=WeatherRecordOut, status_code=201)
async def create_weather_record(payload: WeatherRecordCreate, db: Session = Depends(get_db)):
    location = await resolve_location(payload.location)
    validate_date_range(payload.start_date, payload.end_date)
    daily = await fetch_daily_temperatures(
        location.latitude, location.longitude, payload.start_date, payload.end_date
    )

    rec = WeatherRecord(
        location_query=payload.location,
        resolved_name=location.name,
        country=location.country,
        latitude=location.latitude,
        longitude=location.longitude,
        start_date=payload.start_date,
        end_date=payload.end_date,
        daily_weather_json=json.dumps(daily),
        notes=payload.notes or "",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _record_to_dict(rec)


# ---------- READ (list + single) ----------
@router.get("", response_model=list[WeatherRecordOut])
def list_weather_records(
    location: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List every record in the DB (any user's), optionally filtered by a
    substring match on how the location was originally entered/resolved."""
    query = db.query(WeatherRecord)
    if location:
        like = f"%{location}%"
        query = query.filter(
            (WeatherRecord.location_query.ilike(like)) | (WeatherRecord.resolved_name.ilike(like))
        )
    records = query.order_by(WeatherRecord.created_at.desc()).all()
    return [_record_to_dict(r) for r in records]


@router.get("/{record_id}", response_model=WeatherRecordOut)
def get_weather_record(record_id: int, db: Session = Depends(get_db)):
    rec = db.query(WeatherRecord).get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    return _record_to_dict(rec)


# ---------- UPDATE ----------
@router.put("/{record_id}", response_model=WeatherRecordOut)
async def update_weather_record(record_id: int, payload: WeatherRecordUpdate, db: Session = Depends(get_db)):
    rec = db.query(WeatherRecord).get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")

    new_start = payload.start_date or rec.start_date
    new_end = payload.end_date or rec.end_date
    location_changed = payload.location is not None
    dates_changed = payload.start_date is not None or payload.end_date is not None

    if location_changed:
        location = await resolve_location(payload.location)
        rec.location_query = payload.location
        rec.resolved_name = location.name
        rec.country = location.country
        rec.latitude = location.latitude
        rec.longitude = location.longitude

    if dates_changed or location_changed:
        validate_date_range(new_start, new_end)
        daily = await fetch_daily_temperatures(rec.latitude, rec.longitude, new_start, new_end)
        rec.start_date = new_start
        rec.end_date = new_end
        rec.daily_weather_json = json.dumps(daily)

    if payload.notes is not None:
        rec.notes = payload.notes

    db.commit()
    db.refresh(rec)
    return _record_to_dict(rec)


# ---------- DELETE ----------
@router.delete("/{record_id}", status_code=204)
def delete_weather_record(record_id: int, db: Session = Depends(get_db)):
    rec = db.query(WeatherRecord).get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(rec)
    db.commit()
    return Response(status_code=204)


# ---------- 2.2 Additional API integration ----------
@router.get("/{record_id}/related")
async def get_related_content(record_id: int, db: Session = Depends(get_db)):
    """Google Maps link + (optional) YouTube videos + air quality for a record's location."""
    rec = db.query(WeatherRecord).get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")

    maps = integrations.google_maps_links(rec.latitude, rec.longitude)
    videos = await integrations.youtube_videos(rec.resolved_name)
    aqi = await integrations.air_quality(rec.latitude, rec.longitude)

    return {
        "location": rec.resolved_name,
        "google_maps": maps,
        "youtube_videos": videos,
        "youtube_note": None if videos or integrations.YOUTUBE_API_KEY else
            "Set YOUTUBE_API_KEY in your environment to enable YouTube video results.",
        "air_quality": aqi,
    }


# ---------- 2.3 Export ----------
@router.get("/export/{fmt}")
def export_records(fmt: str, record_id: Optional[int] = None, db: Session = Depends(get_db)):
    fmt = fmt.lower()
    if fmt not in EXPORTERS:
        raise HTTPException(status_code=400, detail=f"Unsupported format '{fmt}'. Choose from: {list(EXPORTERS)}")

    query = db.query(WeatherRecord)
    if record_id is not None:
        query = query.filter(WeatherRecord.id == record_id)
    records = [_record_to_dict(r) for r in query.all()]
    if record_id is not None and not records:
        raise HTTPException(status_code=404, detail="Record not found")

    exporter_fn, media_type, ext = EXPORTERS[fmt]
    content = exporter_fn(records)
    filename = f"weather_records.{ext}" if record_id is None else f"weather_record_{record_id}.{ext}"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
