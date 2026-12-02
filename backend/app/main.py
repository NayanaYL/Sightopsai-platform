from app.database import check_database_connection
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, APP_VERSION

from app.api.projects import router as projects_router
from app.api.auth import router as auth_router
from app.api.inspection_registry import router as inspection_registry_router
from app.api.model_library import router as model_library_router

app = FastAPI(
    title=APP_NAME,
    description="Industrial AI Vision Inspection Platform",
    version=APP_VERSION
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def root():
    return {
        "product": APP_NAME,
        "version": APP_VERSION,
        "status": "online"
    }


@app.get("/api/health", tags=["System"])
def health_check():

    database_connected = check_database_connection()

    return {
        "backend": "online",
        "database": (
            "connected"
            if database_connected
            else "disconnected"
        ),
        "database_type": "MongoDB Atlas",
        "status": (
            "healthy"
            if database_connected
            else "degraded"
        )
    }


# Register API routers
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(inspection_registry_router)
app.include_router(model_library_router)
