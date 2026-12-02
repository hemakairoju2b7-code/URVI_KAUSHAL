"""
Crop Stress and Irrigation Assistant — FastAPI Application Entrypoint.
Integrates existing trained Random Forest prediction logic, MySQL database
persistence, optional weather integration, and serves the farmer-friendly
frontend directly on the root path (no login required).
"""

import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIR, settings
from app.routes import assessments, fields, legacy_predict, weather

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="UrviKaushal — Crop Stress and Irrigation Assistant",
    description="Farmer-centric crop stress and irrigation guidance backed by MySQL and existing trained Random Forest model.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Log technical errors on backend; never expose stack traces or SQL errors to farmers."""
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong on our side. Please try again."},
    )


# Include preserved legacy prediction routes + farmer API routes
app.include_router(legacy_predict.router)
app.include_router(fields.router)
app.include_router(assessments.router)
app.include_router(weather.router)

# Serve farmer-friendly frontend static assets
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_home():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Crop Stress Prediction API is running"}
