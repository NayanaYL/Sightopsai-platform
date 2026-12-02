from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InspectionMethodConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method_id: str = Field(min_length=1, max_length=100)
    parameters: dict[str, Any] = Field(default_factory=dict)


class InspectionConfigurationSave(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    domain: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=100)
    methods: list[InspectionMethodConfiguration] = Field(min_length=1, max_length=30)
