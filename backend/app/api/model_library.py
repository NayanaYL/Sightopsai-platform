from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from app.core.security import get_current_user
from app.database import training_jobs_collection
from app.schemas.model_library import (
    DatasetClassCreate,
    DatasetCreate,
    DatasetSplitRequest,
    DatasetUpdate,
    ImageAnnotationsSave,
    ModelImportMetadata,
    ModelMetadataUpdate,
    ProjectModelConfigurationSave
)
from app.services.ai_registry import get_engine_registry
from app.services.dataset_service import (
    _image_path,
    add_dataset_class,
    create_dataset,
    delete_dataset,
    delete_dataset_image,
    get_dataset,
    get_image_annotations,
    list_dataset_images,
    list_dataset_versions,
    list_datasets,
    save_image_annotations,
    split_dataset,
    upload_dataset_images,
    update_dataset,
    validate_dataset
)
from app.services.inspection_registry import get_domain, get_inspection
from app.services.model_library_service import (
    delete_registered_model,
    get_model_initialization_readiness,
    get_project_model_configuration,
    get_registered_model,
    import_trained_model,
    list_registered_models,
    save_project_model_configuration,
    update_registered_model,
    validate_model_metadata,
    validate_project_model_configuration
)
from app.services.project_service import get_project


router = APIRouter(
    prefix="/api/model-library",
    tags=["AI Model Library"],
    dependencies=[Depends(get_current_user)]
)


@router.get("/registry")
def read_registry(
    domain: str | None = None,
    category: str | None = None,
    method_ids: str | None = None
):
    domain_record = get_domain(domain) if domain else None
    if domain and domain_record is None:
        raise HTTPException(status_code=422, detail="Unsupported domain.")
    if category and domain_record and category not in {
        item["id"] for item in domain_record["categories"]
    }:
        raise HTTPException(status_code=422, detail="Unsupported inspection category.")

    selected_method_ids = (
        [item for item in method_ids.split(",") if item]
        if method_ids is not None
        else None
    )
    if selected_method_ids is not None:
        for method_id in selected_method_ids:
            method = get_inspection(method_id)
            if method is None:
                raise HTTPException(status_code=422, detail="Unsupported inspection method.")
            if domain_record and domain_record["name"] not in method["supported_domains"]:
                raise HTTPException(status_code=422, detail="Inspection method is incompatible with the selected domain.")
            if category and category not in method["supported_categories"]:
                raise HTTPException(status_code=422, detail="Inspection method is incompatible with the selected category.")
    try:
        readiness = get_engine_registry(
            domain=domain_record["name"] if domain_record else None,
            category=category,
            method_ids=selected_method_ids
        )
        models = list_registered_models(
            domain=domain_record["name"] if domain_record else None,
            method_id=selected_method_ids[0] if selected_method_ids and len(selected_method_ids) == 1 else None
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve model registry") from error
    return {
        **readiness,
        "models": models
    }


@router.get("/models")
def list_models(domain: str | None = None, method_id: str | None = None):
    domain_record = get_domain(domain) if domain else None
    if domain and domain_record is None:
        raise HTTPException(status_code=422, detail="Unsupported domain.")
    if method_id and get_inspection(method_id) is None:
        raise HTTPException(status_code=422, detail="Unsupported inspection method.")
    try:
        return list_registered_models(
            domain=domain_record["name"] if domain_record else None,
            method_id=method_id
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve registered models") from error


@router.post("/models/import", status_code=201)
async def import_model(
    metadata: str = Form(...),
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user)
):
    try:
        model_metadata = ModelImportMetadata.model_validate_json(metadata)
        errors = validate_model_metadata(model_metadata)
        if errors:
            raise HTTPException(status_code=422, detail=errors)
        return await import_trained_model(
            model_metadata,
            file,
            user.get("id", "")
        )
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=500, detail="Unable to store uploaded model file") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model registry database operation failed") from error
    finally:
        await file.close()


@router.get("/models/{model_id}")
def read_model(model_id: str):
    try:
        model = get_registered_model(model_id)
        if model is None:
            raise HTTPException(status_code=404, detail="Model not found.")
        return model
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve model") from error


@router.patch("/models/{model_id}")
def update_model(model_id: str, data: ModelMetadataUpdate):
    try:
        model = update_registered_model(model_id, data)
        if model is None:
            raise HTTPException(status_code=404, detail="Model not found.")
        return model
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model registry database operation failed") from error


@router.get("/models/{model_id}/readiness")
def read_model_readiness(model_id: str):
    try:
        readiness = get_model_initialization_readiness(model_id)
        if readiness is None:
            raise HTTPException(status_code=404, detail="Model not found.")
        return readiness
    except OSError as error:
        raise HTTPException(status_code=503, detail="Unable to verify model file integrity") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model registry database operation failed") from error


@router.post("/models/{model_id}/initialization-test")
def test_model_initialization(model_id: str):
    try:
        readiness = get_model_initialization_readiness(model_id)
        if readiness is None:
            raise HTTPException(status_code=404, detail="Model not found.")
    except OSError as error:
        raise HTTPException(status_code=503, detail="Unable to verify model file integrity") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model registry database operation failed") from error
    raise HTTPException(
        status_code=409,
        detail={
            "status": "Not Configured",
            "message": readiness["detail"],
            "readiness": readiness
        }
    )


@router.delete("/models/{model_id}")
def delete_model(model_id: str):
    try:
        deleted = delete_registered_model(model_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Model not found.")
        return {"deleted": True, "id": model_id}
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=503, detail="Unable to remove model file") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model registry database operation failed") from error


@router.get("/projects/{project_id}/configuration")
def read_project_models(project_id: str):
    try:
        configuration = get_project_model_configuration(project_id)
        if configuration is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        return configuration
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve project model configuration") from error


@router.put("/projects/{project_id}/configuration")
def save_project_models(project_id: str, data: ProjectModelConfigurationSave):
    try:
        project_configuration = get_project_model_configuration(project_id)
        if project_configuration is None:
            raise HTTPException(status_code=404, detail="Project not found.")

        project = get_project(project_id)
        errors = validate_project_model_configuration(project, data)
        if errors:
            raise HTTPException(status_code=422, detail=errors)

        saved = save_project_model_configuration(project_id, data)
        if saved is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        if isinstance(saved, list):
            raise HTTPException(status_code=422, detail=saved)
        return saved
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to save project model configuration") from error


@router.post("/projects/{project_id}/configuration/validate")
def validate_project_models(project_id: str, data: ProjectModelConfigurationSave):
    try:
        project = get_project(project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        errors = validate_project_model_configuration(project, data)
        if errors:
            raise HTTPException(status_code=422, detail=errors)
        return {"valid": True, "errors": []}
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to validate project model configuration") from error


@router.get("/datasets")
def read_datasets(domain: str | None = None):
    if domain and get_domain(domain) is None:
        raise HTTPException(status_code=422, detail="Unsupported domain.")
    try:
        return list_datasets(domain=domain)
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve datasets") from error


@router.post("/datasets", status_code=201)
def create_new_dataset(data: DatasetCreate, user: dict = Depends(get_current_user)):
    try:
        return create_dataset(data, user.get("id", ""))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=500, detail="Unable to create dataset storage") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to create dataset") from error


@router.patch("/datasets/{dataset_id}")
def update_existing_dataset(dataset_id: str, data: DatasetUpdate):
    try:
        dataset = update_dataset(dataset_id, data)
        if dataset is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return dataset
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to update dataset") from error


@router.delete("/datasets/{dataset_id}")
def delete_existing_dataset(dataset_id: str):
    try:
        if not delete_dataset(dataset_id):
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return {"deleted": True, "dataset_id": dataset_id}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=503, detail="Unable to remove dataset files") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to delete dataset") from error


@router.get("/datasets/{dataset_id}")
def read_dataset(dataset_id: str):
    try:
        dataset = get_dataset(dataset_id)
        if dataset is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        images = list_dataset_images(dataset_id)
        return {
            **dataset,
            "image_count": len(images or []),
            "annotated_count": sum(
                bool(image.get("annotated") or image.get("negative_example"))
                for image in images or []
            )
        }
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve dataset") from error


@router.get("/datasets/{dataset_id}/images")
def read_dataset_images(dataset_id: str):
    try:
        images = list_dataset_images(dataset_id)
        if images is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return images
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve dataset images") from error


@router.post("/datasets/{dataset_id}/images", status_code=201)
async def upload_images(
    dataset_id: str,
    files: list[UploadFile] = File(...),
    user: dict = Depends(get_current_user)
):
    del user
    try:
        images = await upload_dataset_images(dataset_id, files)
        if images is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return images
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=500, detail="Unable to store uploaded dataset images") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Dataset database operation failed") from error
    finally:
        for upload in files:
            await upload.close()


@router.get("/datasets/{dataset_id}/images/{image_id}/file")
def read_dataset_image_file(dataset_id: str, image_id: str):
    try:
        dataset = get_dataset(dataset_id)
        images = list_dataset_images(dataset_id)
        if dataset is None or images is None:
            raise HTTPException(status_code=404, detail="Dataset or image not found.")
        image = next((item for item in images if item["id"] == image_id), None)
        if image is None:
            raise HTTPException(status_code=404, detail="Dataset or image not found.")
        path = _image_path(dataset_id, image)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Image file is missing.")
        return FileResponse(path, media_type=image.get("content_type", "application/octet-stream"))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve dataset image") from error

@router.delete("/datasets/{dataset_id}/images/{image_id}")
def remove_dataset_image(dataset_id: str, image_id: str):
    try:
        if not delete_dataset_image(dataset_id, image_id):
            raise HTTPException(status_code=404, detail="Dataset image not found.")
        return {"deleted": True, "image_id": image_id}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=503, detail="Unable to remove dataset image") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Dataset database operation failed") from error


@router.post("/datasets/{dataset_id}/classes", status_code=201)
def create_dataset_class(dataset_id: str, data: DatasetClassCreate):
    try:
        dataset = add_dataset_class(dataset_id, data.name)
        if dataset is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return dataset["classes"][-1]
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to update dataset classes") from error


@router.get("/datasets/{dataset_id}/images/{image_id}/annotations")
def read_image_annotations(dataset_id: str, image_id: str):
    try:
        annotations = get_image_annotations(dataset_id, image_id)
        if annotations is None:
            raise HTTPException(status_code=404, detail="Dataset image not found.")
        return annotations
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve annotations") from error


@router.put("/datasets/{dataset_id}/images/{image_id}/annotations")
def update_image_annotations(
    dataset_id: str,
    image_id: str,
    data: ImageAnnotationsSave
):
    try:
        annotations = save_image_annotations(dataset_id, image_id, data)
        if annotations is None:
            raise HTTPException(status_code=404, detail="Dataset image not found.")
        return annotations
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to save annotations") from error


@router.post("/datasets/{dataset_id}/validate")
def validate_dataset_endpoint(dataset_id: str):
    try:
        result = validate_dataset(dataset_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return result
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to validate dataset") from error


@router.post("/datasets/{dataset_id}/split", status_code=201)
def split_dataset_endpoint(dataset_id: str, data: DatasetSplitRequest):
    try:
        version = split_dataset(dataset_id, data)
        if version is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return version
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except OSError as error:
        raise HTTPException(status_code=500, detail="Unable to prepare dataset version") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to save dataset version") from error


@router.get("/datasets/{dataset_id}/versions")
def read_dataset_versions(dataset_id: str):
    try:
        versions = list_dataset_versions(dataset_id)
        if versions is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        return versions
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve dataset versions") from error


@router.get("/training-jobs")
def list_training_jobs():
    try:
        return list(
            training_jobs_collection.find({}, {"_id": 0}).sort("created_at", -1)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Unable to retrieve training history") from error


@router.get("/training-readiness")
def read_training_readiness():
    readiness = get_engine_registry()
    yolo = next(
        (engine for engine in readiness["engines"] if engine["id"] == "yolo"),
        None
    )
    return {
        "available": bool(yolo and yolo["dependencies_available"]),
        "status": yolo["status"] if yolo else "Dependency Required",
        "detail": (
            yolo["detail"] if yolo
            else "YOLO is not compatible with any registered inspection method."
        ),
        "training_jobs_enabled": False,
        "reason": "A production-isolated training worker is not configured."
    }
