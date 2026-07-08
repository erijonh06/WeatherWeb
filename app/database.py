"""
Database configuration.

Uses SQLite by default (zero setup, file-based, perfect for an assessment
project) via SQLAlchemy's ORM. Because everything goes through SQLAlchemy,
swapping SQLITE_URL for a Postgres/MySQL connection string is the only
change needed to move to a "real" production database.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./weather_app.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
