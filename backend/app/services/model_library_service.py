import hashlib
import importlib.util
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from app.config import MODEL_STORAGE_DIR
from app.database import ai_models_collection, projects_collection
from app.schemas.model_library import (
    ModelImportMetadata,
    ModelMetadataUpdate,
    ProjectModelConfigurationSave
)
from app.services.ai_registry import ENGINE_DEFINITIONS
from app.services.inspection_registry import get_domain, get_inspection

MAX_MODEL_SIZE = 512 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def get_engine_definition(engine_id):
    return next(
        (item for item in ENGINE_DEFINITIONS if item["id"] == engine_id),
        None
    )


def validate_model_metadata(metadata: ModelImportMetadata):
    errors = []
    import json

    metadata_size = len(json.dumps(metadata.model_dump(), default=str).encode("utf-8"))
    if metadata_size > 100 * 1024:
        errors.append("Model metadata must be no larger than 100 KiB.")

    domain = get_domain(metadata.supported_domain)
    if domain is None:
        return ["Select a supported domain."]

    if len(set(metadata.supported_inspection_methods)) != len(
        metadata.supported_inspection_methods
    ):
        errors.append("Inspection methods must be unique.")

    for method_id in metadata.supported_inspection_methods:
        method = get_inspection(method_id)
        if method is None:
            errors.append("Unsupported inspection method: " + method_id)
            continue
        if domain["name"] not in method["supported_domains"]:
            errors.append(method["name"] + " is not supported by the selected domain.")
            continue
        if metadata.task == "ocr":
            compatible = bool(
                {"EasyOCR", "Tesseract"} & set(method["supported_engines"])
            )
        else:
            compatible = "YOLO" in method["supported_engines"]
        if not compatible:
            errors.append(
                metadata.task + " models are not compatible with " + method["name"] + "."
            )
    return errors


def _registered_model_compatible(model, method, domain_name):
    if model.get("supported_domain") != domain_name:
        return False
    if method["id"] not in model.get("supported_inspection_methods", []):
        return False
    if model.get("task") == "ocr":
        return bool({"EasyOCR", "Tesseract"} & set(method["supported_engines"]))
    return (
        model.get("task") in {"detection", "segmentation"}
        and "YOLO" in method["supported_engines"]
    )


async def import_trained_model(
    metadata: ModelImportMetadata,
    upload: UploadFile,
    imported_by: str = ""
):
    errors = validate_model_metadata(metadata)
    if errors:
        raise ValueError(" ".join(errors))

    filename = upload.filename or ""
    if Path(filename).suffix.casefold() != ".pt":
        raise ValueError("Only .pt model files are accepted.")

    model_id = str(uuid.uuid4())
    target_path = (MODEL_STORAGE_DIR / (model_id + ".pt")).resolve()
    storage_root = MODEL_STORAGE_DIR.resolve()
    if target_path.parent != storage_root:
        raise ValueError("Invalid model storage path.")

    MODEL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    size = 0
    first_bytes = b""
    stored = False
    created_file = False
    try:
        with target_path.open("xb") as destination:
            created_file = True
            while chunk := await upload.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_MODEL_SIZE:
                    raise ValueError("Model file exceeds the 512 MiB upload limit.")
                if len(first_bytes) < 4:
                    first_bytes += chunk[:4 - len(first_bytes)]
                hasher.update(chunk)
                destination.write(chunk)

        if not (first_bytes.startswith(b"PK\x03\x04") or first_bytes.startswith(b"\x80")):
            raise ValueError("The uploaded file does not have a supported PyTorch checkpoint signature.")

        now = _utc_now()
        model = {
            "id": model_id,
            **metadata.model_dump(),
            "source": "imported",
            "format": ".pt",
            "original_filename": Path(filename).name[:255],
            "weights_ref": "models/" + model_id + ".pt",
            "file_size_bytes": size,
            "sha256": hasher.hexdigest(),
            "trust_status": "quarantined",
            "initialization_status": "Not Tested",
            "readiness_status": "Not Configured",
            "execution_ready": False,
            "imported_by": imported_by,
            "created_at": now,
            "updated_at": now
        }
        duplicate = ai_models_collection.find_one({
            "name": metadata.name,
            "version": metadata.version
        })
        if duplicate:
            raise ValueError("A model with this name and version is already registered.")
        ai_models_collection.insert_one(model.copy())
        stored = True
        return model
    finally:
        if created_file and not stored:
            try:
                target_path.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise OSError("Unable to clean up the incomplete model upload.") from cleanup_error


def list_registered_models(domain=None, method_id=None):
    models = list(ai_models_collection.find({}, {"_id": 0}).sort("created_at", -1))
    if domain is not None:
        models = [model for model in models if model.get("supported_domain") == domain]
    if method_id is not None:
        models = [
            model for model in models
            if method_id in model.get("supported_inspection_methods", [])
        ]
    return models


def get_registered_model(model_id):
    return ai_models_collection.find_one({"id": model_id}, {"_id": 0})


def update_registered_model(model_id, data: ModelMetadataUpdate):
    update = data.model_dump(exclude_unset=True, exclude_none=True)
    if not update:
        return get_registered_model(model_id)
    existing = get_registered_model(model_id)
    if existing is None:
        return None
    requested_name = update.get("name", existing["name"])
    requested_version = update.get("version", existing["version"])
    duplicate = ai_models_collection.find_one({
        "id": {"$ne": model_id},
        "name": requested_name,
        "version": requested_version
    })
    if duplicate:
        raise ValueError("A model with this name and version is already registered.")
    update["updated_at"] = _utc_now()
    result = ai_models_collection.update_one({"id": model_id}, {"$set": update})
    if result.matched_count == 0:
        return None
    return get_registered_model(model_id)


def delete_registered_model(model_id):
    referenced = projects_collection.count_documents({
        "model_configuration.methods.model_ids": model_id
    })
    if referenced:
        raise ValueError("This model is selected by an existing project and cannot be deleted.")

    model = get_registered_model(model_id)
    if model is None:
        return False

    reference = model.get("weights_ref", "")
    expected_prefix = "models/"
    filename = reference[len(expected_prefix):] if reference.startswith(expected_prefix) else ""
    if not filename or Path(filename).name != filename:
        raise ValueError("Stored model reference is invalid; refusing to delete the file.")

    model_path = (MODEL_STORAGE_DIR / filename).resolve()
    storage_root = MODEL_STORAGE_DIR.resolve()
    if model_path.parent != storage_root:
        raise ValueError("Stored model path escapes the model storage directory.")
    if model_path.exists():
        model_path.unlink()
    ai_models_collection.delete_one({"id": model_id})
    return True


def get_model_initialization_readiness(model_id):
    model = get_registered_model(model_id)
    if model is None:
        return None

    dependencies = {
        "torch": importlib.util.find_spec("torch") is not None,
        "ultralytics": importlib.util.find_spec("ultralytics") is not None
    }
    weights_path = (MODEL_STORAGE_DIR / Path(model.get("weights_ref", "")).name).resolve()
    safe_path = weights_path.parent == MODEL_STORAGE_DIR.resolve()
    file_exists = safe_path and weights_path.is_file()
    return {
        "model_id": model_id,
        "dependency_status": dependencies,
        "file_integrity": {
            "exists": file_exists,
            "sha256_matches": (
                file_exists and _hash_file(weights_path) == model.get("sha256")
            )
        },
        "initialization_status": "Not Tested",
        "execution_ready": False,
        "detail": (
            "Model files are quarantined and are never deserialized in the API process. "
            "A trusted isolated initializer is not configured."
        )
    }


def _hash_file(path):
    hasher = hashlib.sha256()
    with path.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(CHUNK_SIZE), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def get_project_model_configuration(project_id):
    project = projects_collection.find_one({"id": project_id}, {"_id": 0})
    if project is None:
        return None
    return {
        "project_id": project_id,
        "domain": project.get("domain", ""),
        "inspection_category": project.get("inspection_category", ""),
        "inspection_methods": project.get("inspection_methods", []),
        "configuration": project.get("model_configuration", {
            "methods": [],
            "execution_ready": False,
            "readiness_status": "Not Configured"
        })
    }


def validate_project_model_configuration(project, data: ProjectModelConfigurationSave):
    domain = get_domain(project.get("domain", ""))
    if domain is None:
        return ["Select a supported domain before configuring models."]

    category = project.get("inspection_category", "")
    active_methods = set(project.get("inspection_methods", []))
    if not active_methods:
        for group in project.get("inspection_configurations", []):
            if group.get("domain") == domain["name"] and group.get("category") == category:
                active_methods.update(
                    item.get("method_id", "") for item in group.get("methods", [])
                )

    errors = []
    for selection in data.methods:
        method = get_inspection(selection.inspection_method_id)
        if method is None or method["id"] not in active_methods:
            errors.append(
                "Inspection method is not selected for this project: "
                + selection.inspection_method_id
            )
            continue
        if domain["name"] not in method["supported_domains"] or category not in method["supported_categories"]:
            errors.append("Selected inspection method does not match the project's domain and category.")
            continue

        compatible_engine_ids = {
            definition["id"]
            for definition in ENGINE_DEFINITIONS
            if definition["name"] in method["supported_engines"]
        }
        if len(selection.engine_ids) != len(set(selection.engine_ids)):
            errors.append(method["name"] + ": engine selections must be unique.")
        if any(engine_id not in compatible_engine_ids for engine_id in selection.engine_ids):
            errors.append(method["name"] + ": one or more selected engines are incompatible.")
        if selection.primary_engine_id and selection.primary_engine_id not in selection.engine_ids:
            errors.append(method["name"] + ": primary engine must be one of the selected engines.")
        if (
            selection.decision_strategy in {"primary", "primary_with_fallback"}
            and not selection.primary_engine_id
        ):
            errors.append(method["name"] + ": select a primary engine for this decision strategy.")
        if selection.decision_strategy == "all_agree" and len(selection.engine_ids) < 2:
            errors.append(method["name"] + ": agreement requires at least two selected engines.")
        if selection.decision_strategy == "majority" and len(selection.engine_ids) < 3:
            errors.append(method["name"] + ": majority voting requires at least three selected engines.")
        if selection.decision_strategy == "primary_with_fallback" and len(selection.engine_ids) < 2:
            errors.append(method["name"] + ": fallback strategy requires at least two selected engines.")

        for model_id in selection.model_ids:
            model = get_registered_model(model_id)
            if model is None:
                errors.append(method["name"] + ": model is not registered: " + model_id)
            elif not _registered_model_compatible(model, method, domain["name"]):
                errors.append(method["name"] + ": selected model is incompatible.")

    return errors


def save_project_model_configuration(project_id, data: ProjectModelConfigurationSave):
    project = projects_collection.find_one({"id": project_id}, {"_id": 0})
    if project is None:
        return None
    errors = validate_project_model_configuration(project, data)
    if errors:
        return errors

    now = _utc_now()
    methods = []
    for selection in data.methods:
        methods.append({
            **selection.model_dump(),
            "models": [
                {
                    "id": model_id,
                    "version": (get_registered_model(model_id) or {}).get("version", "")
                }
                for model_id in selection.model_ids
            ],
            "readiness_status": "Not Configured",
            "execution_ready": False
        })

    configuration = {
        "methods": methods,
        "readiness_status": "Not Configured",
        "execution_ready": False,
        "updated_at": now
    }
    result = projects_collection.update_one(
        {"id": project_id},
        {"$set": {
            "model_configuration": configuration,
            "updated_at": now
        }}
    )
    if result.matched_count == 0:
        return None

    return {
        "project_id": project_id,
        "domain": project.get("domain", ""),
        "inspection_category": project.get("inspection_category", ""),
        "inspection_methods": project.get("inspection_methods", []),
        "configuration": configuration
    }
