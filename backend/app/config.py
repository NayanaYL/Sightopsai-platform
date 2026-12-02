import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

APP_NAME = os.getenv(
    "APP_NAME",
    "SightOpsAI Vision Platform"
)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017"
)

MONGO_DB = os.getenv("MONGO_DB", "sightops_vision")

STORAGE_DIR = BASE_DIR / "storage"
CAPTURE_DIR = STORAGE_DIR / "captures"
PREDICTION_DIR = STORAGE_DIR / "predictions"
DATASET_STORAGE_DIR = STORAGE_DIR / "datasets"
MODEL_STORAGE_DIR = STORAGE_DIR / "models"
TRAINING_STORAGE_DIR = STORAGE_DIR / "training_runs"
MODEL_DIR = BASE_DIR / "model_weights"

for directory in [
    CAPTURE_DIR,
    PREDICTION_DIR,
    DATASET_STORAGE_DIR,
    MODEL_STORAGE_DIR,
    TRAINING_STORAGE_DIR,
    MODEL_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)