from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Text
from sqlalchemy.sql import func
from .database import Base


class WeatherRecord(Base):
    """
    A single CRUD record: a location + date range that a user asked about,
    together with the daily temperature data we fetched for it.
    """

    __tablename__ = "weather_records"

    id = Column(Integer, primary_key=True, index=True)

    # What the user typed in (kept as-is for transparency / auditing)
    location_query = Column(String, nullable=False)

    # What we resolved it to after geocoding / validation
    resolved_name = Column(String, nullable=False)
    country = Column(String, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)

    # JSON-encoded string: list of {"date": ..., "temp_max": ..., "temp_min": ..., "temp_mean": ...}
    daily_weather_json = Column(Text, nullable=False)

    # Free-text field the user is allowed to edit (notes about the trip/record)
    notes = Column(String, nullable=True, default="")

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
