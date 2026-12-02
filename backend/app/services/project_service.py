
from uuid import uuid4
from datetime import datetime, timezone

from app.database import projects_collection
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate
)
from app.services.inspection_registry import get_domain, get_inspections

# CREATE PROJECT
def create_project(data: ProjectCreate):

    current_time = datetime.now(
        timezone.utc
    ).isoformat()

    project = {
        "id": str(uuid4()),
        "name": data.name,
        "description": data.description or "",
        "domain": data.domain,
        "inspection_type": data.inspection_type,
        "status": "draft",
        "created_at": current_time,
        "updated_at": current_time
    }

    projects_collection.insert_one(project.copy())

    return project

# GET ALL PROJECTS
def get_all_projects():

    projects = projects_collection.find(
        {},
        {"_id": 0}
    ).sort("created_at", -1)

    return list(projects)

# GET SINGLE PROJECT
def get_project(project_id: str):

    project = projects_collection.find_one(
        {"id": project_id},
        {"_id": 0}
    )

    return project

# UPDATE PROJECT
def update_project(
    project_id: str,
    data: ProjectUpdate
):

    update_data = data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        return get_project(project_id)

    requested_domain = update_data.get("domain")
    if requested_domain:
        current_project = get_project(project_id)
        if current_project is None:
            return None

    if requested_domain and (
        requested_domain != current_project.get("domain", "")
        and current_project.get("inspection_type")
    ):
        configurations = current_project.get("inspection_configurations", [])
        previous_domain = get_domain(current_project.get("domain", ""))
        if previous_domain:
            previous_methods = get_inspections(previous_domain["id"])
            legacy_method = next(
                (
                    method for method in previous_methods
                    if method["name"] == current_project["inspection_type"]
                ),
                None
            )
            if legacy_method:
                category = current_project.get("inspection_category", "")
                if category not in legacy_method["supported_categories"]:
                    category = legacy_method["supported_categories"][0]

                if not any(
                    item.get("domain") == previous_domain["name"]
                    and item.get("category") == category
                    for item in configurations
                ):
                    default_parameters = {
                        field["key"]: field.get("default")
                        for field in legacy_method["configuration_schema"]
                    }
                    configurations.append({
                        "domain": previous_domain["name"],
                        "category": category,
                        "methods": [{
                            "method_id": legacy_method["id"],
                            "name": legacy_method["name"],
                            "parameters": default_parameters,
                            "implementation_status": legacy_method["implementation_status"],
                            "execution_ready": False,
                            "readiness_note": (
                                "Preserved from the legacy inspection_type field. "
                                "Review the parameters before using this configuration."
                            ),
                            "legacy_migration": True
                        }],
                        "updated_at": current_project.get("updated_at", "")
                    })
                    update_data["inspection_configurations"] = configurations

    update_data["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    result = projects_collection.update_one(
        {"id": project_id},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        return None

    return get_project(project_id)

# DELETE PROJECT
def delete_project(project_id: str):

    result = projects_collection.delete_one(
        {"id": project_id}
    )

    return result.deleted_count > 0