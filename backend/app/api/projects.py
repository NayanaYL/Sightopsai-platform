from fastapi import APIRouter, HTTPException, Depends
from app.core.security import get_current_user
from pymongo.errors import PyMongoError

from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse
)
from app.schemas.inspection import InspectionConfigurationSave

from app.services.project_service import (
    create_project,
    get_all_projects,
    get_project,
    update_project,
    delete_project
)
from app.services.inspection_config_service import (
    get_project_inspection_configurations,
    save_inspection_configuration,
    validate_inspection_configuration
)
from app.services.inspection_registry import get_domain

router = APIRouter(
    prefix="/api/projects",
    tags=["Projects"],
    dependencies=[Depends(get_current_user)]
)

# CREATE
@router.post(
    "/",
    response_model=ProjectResponse,
    status_code=201
)
def create(data: ProjectCreate):

    try:
        return create_project(data)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Database operation failed"
        )

# READ ALL
@router.get(
    "/",
    response_model=list[ProjectResponse]
)
def get_all():

    try:
        return get_all_projects()

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve projects"
        )

# READ ONE
@router.get(
    "/{project_id}",
    response_model=ProjectResponse
)
def get_one(project_id: str):

    try:
        project = get_project(project_id)

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return project

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Database operation failed"
        )

# UPDATE
@router.patch(
    "/{project_id}",
    response_model=ProjectResponse
)
def update(
    project_id: str,
    data: ProjectUpdate
):

    try:
        if data.domain is not None and get_domain(data.domain) is None:
            raise HTTPException(
                status_code=422,
                detail="Select a supported inspection domain"
            )

        project = update_project(
            project_id,
            data
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return project

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to update project"
        )


@router.get("/{project_id}/inspection-configurations")
def get_inspection_configurations(project_id: str):
    try:
        project = get_project(project_id)
        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )
        return get_project_inspection_configurations(project)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve inspection configuration"
        )


@router.post("/{project_id}/inspection-configurations/validate")
def validate_project_inspection_configuration(
    project_id: str,
    data: InspectionConfigurationSave
):
    try:
        if get_project(project_id) is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        errors = validate_inspection_configuration(data)
        if errors:
            raise HTTPException(
                status_code=422,
                detail=errors
            )
        return {"valid": True, "errors": []}

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to validate project configuration"
        )


@router.put("/{project_id}/inspection-configurations")
def save_project_inspection_configuration(
    project_id: str,
    data: InspectionConfigurationSave
):
    try:
        errors = validate_inspection_configuration(data)
        if errors:
            raise HTTPException(
                status_code=422,
                detail=errors
            )

        configuration = save_inspection_configuration(project_id, data)
        if configuration is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )
        return configuration

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to save inspection configuration"
        )

# DELETE
@router.delete("/{project_id}")
def delete(project_id: str):

    try:
        deleted = delete_project(project_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return {
            "message": "Project deleted successfully",
            "id": project_id
        }

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to delete project"
        )