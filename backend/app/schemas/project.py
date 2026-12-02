
from typing import Any, Optional

from pydantic import BaseModel, Field, ConfigDict


class ProjectCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    name: str = Field(
        min_length=1,
        max_length=100
    )

    description: Optional[str] = Field(
        default="",
        max_length=1000
    )

    domain: str = ""

    inspection_type: str = ""


class ProjectUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    description: Optional[str] = Field(
        default=None,
        max_length=1000
    )

    domain: Optional[str] = None

    inspection_type: Optional[str] = None

    inspection_category: Optional[str] = None

    inspection_methods: Optional[list[str]] = None

    inspection_configurations: Optional[list[dict[str, Any]]] = None

    configuration_status: Optional[str] = None


class ProjectResponse(ProjectCreate):

    id: str

    inspection_category: str = ""

    inspection_methods: list[str] = Field(default_factory=list)

    inspection_configurations: list[dict[str, Any]] = Field(default_factory=list)

    configuration_status: str = "Configuration Available"

    status: str

    created_at: str

    updated_at: str
