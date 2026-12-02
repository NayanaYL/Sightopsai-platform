from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)


class ModelImportMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    version: str = Field(min_length=1, max_length=50)
    description: str = Field(default="", max_length=2000)
    architecture: str = Field(min_length=1, max_length=100)
    task: Literal["detection", "segmentation", "ocr"]
    supported_domain: str = Field(min_length=1, max_length=100)
    supported_inspection_methods: list[str] = Field(min_length=1, max_length=30)
    supported_classes: list[str] = Field(default_factory=list, max_length=500)
    training_metadata: dict[str, Any] = Field(default_factory=dict)
    evaluation_metrics: dict[str, Any] = Field(default_factory=dict)


class ModelMetadataUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    version: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=2000)
    supported_classes: list[str] | None = Field(default=None, max_length=500)


class ProjectMethodModelConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inspection_method_id: str = Field(min_length=1, max_length=100)
    engine_ids: list[str] = Field(min_length=1, max_length=10)
    model_ids: list[str] = Field(default_factory=list, max_length=10)
    parameters: dict[str, Any] = Field(default_factory=dict)
    decision_strategy: Literal[
        "primary", "all_agree", "majority", "primary_with_fallback", "manual_review"
    ] = "primary"
    primary_engine_id: str | None = None


class ProjectModelConfigurationSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    methods: list[ProjectMethodModelConfiguration] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def unique_inspection_methods(self):
        ids = [item.inspection_method_id for item in self.methods]
        if len(ids) != len(set(ids)):
            raise ValueError("Each inspection method can only have one model configuration.")
        return self


class DatasetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    version: str = Field(default="1.0", min_length=1, max_length=50)
    domain: str = Field(min_length=1, max_length=100)
    inspection_category: str = Field(min_length=1, max_length=100)
    inspection_methods: list[str] = Field(min_length=1, max_length=30)
    task: Literal["detection", "segmentation", "ocr"]
    format: Literal["yolo", "ocr_json"] = "yolo"

    @model_validator(mode="after")
    def dataset_format_matches_task(self):
        if self.task == "ocr" and self.format != "ocr_json":
            raise ValueError("OCR datasets must use the OCR annotation format.")
        if self.task != "ocr" and self.format != "yolo":
            raise ValueError("Detection and segmentation datasets must use YOLO format.")
        return self


class DatasetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    version: str | None = Field(default=None, min_length=1, max_length=50)


class DatasetClassCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)


class AnnotationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: int = Field(ge=0)
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    polygon: list[float] | None = Field(default=None, min_length=6, max_length=20000)
    text: str | None = Field(default=None, max_length=1000)

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, bbox):
        if bbox is None:
            return bbox
        x_center, y_center, width, height = bbox
        if not all(0 <= value <= 1 for value in bbox):
            raise ValueError("YOLO box coordinates must be normalized between 0 and 1.")
        if width <= 0 or height <= 0:
            raise ValueError("Bounding box width and height must be greater than zero.")
        if x_center - width / 2 < 0 or x_center + width / 2 > 1:
            raise ValueError("Bounding box extends beyond the image width.")
        if y_center - height / 2 < 0 or y_center + height / 2 > 1:
            raise ValueError("Bounding box extends beyond the image height.")
        return bbox

    @field_validator("polygon")
    @classmethod
    def validate_polygon(cls, polygon):
        if polygon is None:
            return polygon
        if len(polygon) % 2:
            raise ValueError("Segmentation polygons must contain x/y coordinate pairs.")
        if not all(0 <= value <= 1 for value in polygon):
            raise ValueError("Polygon coordinates must be normalized between 0 and 1.")
        return polygon

    @model_validator(mode="after")
    def require_annotation_geometry(self):
        if self.bbox is None and self.polygon is None and self.text is None:
            raise ValueError("Annotation requires a box, polygon, or text label.")
        return self


class ImageAnnotationsSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: Literal["detection", "segmentation", "ocr"]
    negative_example: bool = False
    annotations: list[AnnotationItem] = Field(default_factory=list, max_length=10000)

    @model_validator(mode="after")
    def task_annotation_shape(self):
        if self.task == "detection" and any(item.bbox is None for item in self.annotations):
            raise ValueError("Detection annotations require bounding boxes.")
        if self.task == "segmentation" and any(item.polygon is None for item in self.annotations):
            raise ValueError("Segmentation annotations require polygons.")
        if self.task == "ocr" and any(item.text is None or item.bbox is None for item in self.annotations):
            raise ValueError("OCR annotations require a bounding box and ground-truth text.")
        if self.negative_example and self.annotations:
            raise ValueError("Negative examples cannot contain annotations.")
        return self


class DatasetSplitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    training_percent: int = Field(default=70, ge=1, le=98)
    validation_percent: int = Field(default=20, ge=1, le=98)
    testing_percent: int = Field(default=10, ge=1, le=98)
    random_seed: int = Field(default=42, ge=0, le=2_147_483_647)
    version_name: str | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def percentages_total_one_hundred(self):
        if self.training_percent + self.validation_percent + self.testing_percent != 100:
            raise ValueError("Training, validation, and testing percentages must total 100.")
        return self
