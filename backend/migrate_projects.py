
import json

from pathlib import Path
from pymongo.errors import PyMongoError

from app.database import (
    projects_collection,
    check_database_connection
)


BASE_DIR = Path(__file__).resolve().parent

JSON_FILE = BASE_DIR / "storage" / "projects.json"


def migrate_projects():

    print("=" * 50)
    print("SightOpsAI - MongoDB Project Migration")
    print("=" * 50)

    if not check_database_connection():
        print("ERROR: MongoDB is not connected.")
        return

    print("MongoDB connection successful.")

    if not JSON_FILE.exists():
        print("ERROR: projects.json not found.")
        return

    try:
        with open(
            JSON_FILE,
            "r",
            encoding="utf-8-sig"
        ) as file:
            projects = json.load(file)

        if not isinstance(projects, list):
            print("ERROR: Invalid JSON structure.")
            return

        for project in projects:
            if not isinstance(project, dict) or not project.get("id"):
                print("ERROR: Invalid project record.")
                return

        print(f"Projects found: {len(projects)}")

        # Prevent duplicate project IDs
        projects_collection.create_index(
            "id",
            unique=True
        )

        inserted = 0
        skipped = 0

        for project in projects:

            result = projects_collection.update_one(
                {"id": project["id"]},
                {"$setOnInsert": project},
                upsert=True
            )

            if result.upserted_id is not None:
                inserted += 1
                print(
                    f"Inserted: {project.get('name')}"
                )
            else:
                skipped += 1
                print(
                    f"Already exists: {project.get('name')}"
                )

        total = projects_collection.count_documents({})

        print("-" * 50)
        print(f"New projects inserted: {inserted}")
        print(f"Existing projects skipped: {skipped}")
        print(f"Total MongoDB projects: {total}")
        print("Migration completed successfully!")
        print("=" * 50)

    except (OSError, ValueError, PyMongoError) as error:
        print(f"Migration failed: {error}")


if __name__ == "__main__":
    migrate_projects()
