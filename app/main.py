from fastapi import FastAPI
from dotenv import load_dotenv

# Load environment variables from a local .env file (if present)
load_dotenv()
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import weather

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Weather CRUD App - Tech Assessment 2",
    description=(
        "Author: Erijon Huruglica.\n\n"
        "About PM Accelerator: Product Manager Accelerator (PMA) is a training and mentorship "
        "company, founded by Dr. Nancy Li, that helps aspiring and current product managers "
        "break into and grow in the field through cohort-based bootcamps, 1:1 coaching, mock "
        "interviews, resume/LinkedIn support, and an active alumni network. Learn more at "
        "https://www.linkedin.com/school/pmaccelerator/"
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(weather.router)


@app.get("/")
def serve_frontend():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")
