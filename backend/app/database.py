
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.config import MONGO_URI, MONGO_DB


# MongoDB client
client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000,
    socketTimeoutMS=10000
)


# Database
db = client[MONGO_DB]


# Collections
users_collection = db["users"]

projects_collection = db["projects"]

inspection_configs_collection = db["inspection_configs"]

hardware_configs_collection = db["hardware_configs"]

ai_models_collection = db["ai_models"]

datasets_collection = db["datasets"]

dataset_images_collection = db["dataset_images"]

dataset_versions_collection = db["dataset_versions"]

annotations_collection = db["annotations"]

training_jobs_collection = db["training_jobs"]

model_evaluations_collection = db["model_evaluations"]

inspection_results_collection = db["inspection_results"]

audit_logs_collection = db["audit_logs"]

system_settings_collection = db["system_settings"]


def check_database_connection():
    try:
        client.admin.command("ping")
        return True

    except PyMongoError:
        return False


def get_database():
    return db
