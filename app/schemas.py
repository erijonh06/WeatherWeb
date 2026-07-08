from datetime import date
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator


class WeatherRecordCreate(BaseModel):
    location: str = Field(..., description="Zip/postal code, city, landmark, town, or 'lat,lon' coordinates")
    start_date: date
    end_date: date
    notes: Optional[str] = ""

    @field_validator("end_date")
    @classmethod
    def end_after_start(cls, v, info):
        start = info.data.get("start_date")
        if start and v < start:
            raise ValueError("end_date must be on or after start_date")
        return v

    @field_validator("location")
    @classmethod
    def location_not_blank(cls, v):
        if not v or not v.strip():
            raise ValueError("location must not be blank")
        return v.strip()


class WeatherRecordUpdate(BaseModel):
    """
    Fields a user is allowed to change after creation.
    Changing location and/or dates triggers re-validation + re-fetch of
    weather data so the stored data never goes stale/inconsistent.
    Notes can be edited freely.
    """
    location: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: Optional[str] = None


class DailyTemperature(BaseModel):
    date: date
    temp_max_c: Optional[float] = None
    temp_min_c: Optional[float] = None
    temp_mean_c: Optional[float] = None


class WeatherRecordOut(BaseModel):
    id: int
    location_query: str
    resolved_name: str
    country: Optional[str] = None
    latitude: float
    longitude: float
    start_date: date
    end_date: date
    daily_weather: List[DailyTemperature]
    notes: Optional[str] = ""
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True
