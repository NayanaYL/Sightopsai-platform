from datetime import datetime, timezone

from app.database import projects_collection
from app.services.inspection_registry import (
    get_domain,
    get_inspection,
    validate_method_parameters
)
from app.schemas.inspection import InspectionConfigurationSave


def validate_inspection_configuration(data: InspectionConfigurationSave):
    domain = get_domain(data.domain)
    if domain is None:
        return ["Select a supported inspection domain."]

    category_ids = {category["id"] for category in domain["categories"]}
    if data.category not in category_ids:
        return ["The selected category is not supported for this domain."]

    method_ids = [method.method_id for method in data.methods]
    if len(method_ids) != len(set(method_ids)):
        return ["An inspection method can only be selected once."]

    errors = []
    for method in data.methods:
        registry_entry = get_inspection(method.method_id)
        if registry_entry is None:
            errors.append("Unsupported inspection method: " + method.method_id)
            continue
        if domain["name"] not in registry_entry["supported_domains"]:
            errors.append(registry_entry["name"] + " is not supported for " + domain["name"] + ".")
            continue
        if data.category not in registry_entry["supported_categories"]:
            errors.append(registry_entry["name"] + " is not supported for the selected category.")
            continue
        errors.extend(
            registry_entry["name"] + ": " + error
            for error in validate_method_parameters(registry_entry, method.parameters)
        )

    return errors


def get_project_inspection_configurations(project):
    return {
        "project_id": project["id"],
        "domain": project.get("domain", ""),
        "inspection_category": project.get("inspection_category", ""),
        "inspection_methods": project.get("inspection_methods", []),
        "inspection_type": project.get("inspection_type", ""),
        "configuration_status": project.get("configuration_status", "Configuration Available"),
        "configurations": project.get("inspection_configurations", [])
    }


def save_inspection_configuration(project_id, data: InspectionConfigurationSave):
    domain = get_domain(data.domain)
    if domain is None:
        return None

    project = projects_collection.find_one({"id": project_id}, {"_id": 0})
    if project is None:
        return None

    now = datetime.now(timezone.utc).isoformat()
    configurations = project.get("inspection_configurations", [])
    saved_methods = []

    for method in data.methods:
        registry_entry = get_inspection(method.method_id)
        saved_methods.append({
            "method_id": method.method_id,
            "name": registry_entry["name"],
            "parameters": method.parameters,
            "implementation_status": registry_entry["implementation_status"],
            "execution_ready": registry_entry["execution_ready"],
            "readiness_note": registry_entry["readiness_note"]
        })

    saved_group = {
        "domain": domain["name"],
        "category": data.category,
        "methods": saved_methods,
        "updated_at": now
    }

    existing_group = next(
        (
            configuration for configuration in configurations
            if configuration.get("domain") == domain["name"]
            and configuration.get("category") == data.category
        ),
        None
    )
    archived_methods = list(
        (existing_group or {}).get("archived_methods", [])
    )
    for existing_method in (existing_group or {}).get("methods", []):
        registry_entry = get_inspection(existing_method.get("method_id", ""))
        if (
            registry_entry is None
            or domain["name"] not in registry_entry["supported_domains"]
            or data.category not in registry_entry["supported_categories"]
        ):
            if existing_method not in archived_methods:
                archived_methods.append(existing_method)
    if archived_methods:
        saved_group["archived_methods"] = archived_methods

    configurations = [
        configuration
        for configuration in configurations
        if not (
            configuration.get("domain") == domain["name"]
            and configuration.get("category") == data.category
        )
    ]
    configurations.append(saved_group)

    update = {
        "domain": domain["name"],
        "inspection_category": data.category,
        "inspection_methods": [method.method_id for method in data.methods],
        "inspection_type": saved_methods[0]["name"],
        "inspection_configurations": configurations,
        "configuration_status": "Configuration Available",
        "updated_at": now
    }
    result = projects_collection.update_one({"id": project_id}, {"$set": update})
    if result.matched_count == 0:
        return None
    project.update(update)
    return get_project_inspection_configurations(project)
