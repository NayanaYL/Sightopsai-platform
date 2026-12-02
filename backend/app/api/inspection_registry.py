from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user
from app.services.inspection_registry import (
    get_domains,
    get_domain,
    get_inspections
)
from app.services.ai_registry import get_engine_registry


router = APIRouter(
    prefix="/api/inspection-registry",
    tags=["Inspection Registry"],
    dependencies=[Depends(get_current_user)]
)


@router.get("/domains")
def list_domains():
    return get_domains()


@router.get("/domains/{domain_id}/inspections")
def list_inspections(domain_id: str, category: str | None = None):
    domain = get_domain(domain_id)
    if domain is None:
        raise HTTPException(status_code=404, detail="Inspection domain not found")

    inspections = get_inspections(domain_id, category)
    if category is not None and category not in {
        item["id"] for item in domain["categories"]
    }:
        raise HTTPException(status_code=422, detail="Category is not supported for this domain")
    return inspections


@router.get("/readiness")
def get_engine_readiness():
    return get_engine_registry()
