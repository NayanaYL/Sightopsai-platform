import hashlib
import json
import random
import shutil
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from fastapi import UploadFile
from pymongo.errors import PyMongoError

from app.config import DATASET_STORAGE_DIR
from app.database import (
    annotations_collection,
    dataset_images_collection,
    dataset_versions_collection,
    datasets_collection
)
from app.schemas.model_library import (
    DatasetCreate,
    DatasetSplitRequest,
    DatasetUpdate,
    ImageAnnotationsSave
)
from app.services.inspection_registry import get_domain, get_inspection

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
MAX_IMAGE_SIZE = 20 * 1024 * 1024
MAX_IMAGES_PER_UPLOAD = 100
MAX_IMAGE_PIXELS = 80_000_000
UPLOAD_CHUNK_SIZE = 256 * 1024
MAX_DATASET_IMAGES = 10_000
MAX_DATASET_SIZE = 5 * 1024 * 1024 * 1024


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _uuid_path(root, identifier):
    try:
        normalized_id = str(uuid.UUID(identifier))
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("Invalid resource identifier.") from error
    root_path = root.resolve()
    result = (root_path / normalized_id).resolve()
    if result.parent != root_path:
        raise ValueError("Resource path escapes its storage root.")
    return result


def _image_path(dataset_id, image):
    dataset_dir = _uuid_path(DATASET_STORAGE_DIR, dataset_id)
    image_id = str(uuid.UUID(image["id"]))
    extension = image.get("extension", "").casefold()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Stored image extension is invalid.")
    result = (dataset_dir / (image_id + extension)).resolve()
    if result.parent != dataset_dir:
        raise ValueError("Image path escapes its dataset directory.")
    return result


def validate_dataset_metadata(data: DatasetCreate):
    domain = get_domain(data.domain)
    if domain is None:
        return ["Select a supported dataset domain."]
    if data.inspection_category not in {
        category["id"] for category in domain["categories"]
    }:
        return ["Dataset category is not supported for the selected domain."]
    if len(set(data.inspection_methods)) != len(data.inspection_methods):
        return ["Dataset inspection methods must be unique."]

    errors = []
    for method_id in data.inspection_methods:
        method = get_inspection(method_id)
        if method is None:
            errors.append("Unsupported inspection method: " + method_id)
            continue
        if domain["name"] not in method["supported_domains"]:
            errors.append(method["name"] + " is incompatible with the selected domain.")
            continue
        if data.inspection_category not in method["supported_categories"]:
            errors.append(method["name"] + " is incompatible with the selected category.")
            continue
        if data.task == "ocr":
            compatible = bool({"EasyOCR", "Tesseract"} & set(method["supported_engines"]))
        else:
            compatible = "YOLO" in method["supported_engines"]
        if not compatible:
            errors.append(method["name"] + " is incompatible with the selected dataset task.")
    return errors


def create_dataset(data: DatasetCreate, created_by: str):
    errors = validate_dataset_metadata(data)
    if errors:
        raise ValueError(" ".join(errors))

    dataset_id = str(uuid.uuid4())
    now = _utc_now()
    dataset = {
        "id": dataset_id,
        **data.model_dump(),
        "classes": [],
        "created_by": created_by,
        "created_at": now,
        "updated_at": now,
        "latest_version_id": None
    }
    _uuid_path(DATASET_STORAGE_DIR, dataset_id).mkdir(parents=True, exist_ok=False)
    try:
        datasets_collection.insert_one(dataset.copy())
    except PyMongoError:
        shutil.rmtree(_uuid_path(DATASET_STORAGE_DIR, dataset_id))
        raise
    return dataset


def get_dataset(dataset_id):
    return datasets_collection.find_one({"id": dataset_id}, {"_id": 0})


def list_datasets(domain=None):
    query = {"domain": domain} if domain else {}
    return list(datasets_collection.find(query, {"_id": 0}).sort("created_at", -1))


def update_dataset(dataset_id, data: DatasetUpdate):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    update = data.model_dump(exclude_unset=True, exclude_none=True)
    if not update:
        return dataset
    update["updated_at"] = _utc_now()
    result = datasets_collection.update_one({"id": dataset_id}, {"$set": update})
    if result.matched_count == 0:
        return None
    return get_dataset(dataset_id)


def delete_dataset(dataset_id):
    if get_dataset(dataset_id) is None:
        return False
    dataset_dir = _uuid_path(DATASET_STORAGE_DIR, dataset_id)
    if dataset_dir.exists():
        shutil.rmtree(dataset_dir)
    annotations_collection.delete_many({"dataset_id": dataset_id})
    dataset_images_collection.delete_many({"dataset_id": dataset_id})
    dataset_versions_collection.delete_many({"dataset_id": dataset_id})
    datasets_collection.delete_one({"id": dataset_id})
    return True


def list_dataset_images(dataset_id):
    if get_dataset(dataset_id) is None:
        return None
    return list(
        dataset_images_collection.find({"dataset_id": dataset_id}, {"_id": 0})
        .sort("created_at", 1)
    )


async def upload_dataset_images(dataset_id, uploads: list[UploadFile]):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    if not uploads or len(uploads) > MAX_IMAGES_PER_UPLOAD:
        raise ValueError("Upload between 1 and 100 images per request.")

    existing_images = list(
        dataset_images_collection.find(
            {"dataset_id": dataset_id},
            {"_id": 0, "file_size_bytes": 1}
        )
    )
    if len(existing_images) + len(uploads) > MAX_DATASET_IMAGES:
        raise ValueError("Dataset image limit of 10,000 would be exceeded.")
    existing_size = sum(image.get("file_size_bytes", 0) for image in existing_images)
    if existing_size >= MAX_DATASET_SIZE:
        raise ValueError("Dataset storage limit of 5 GiB has been reached.")

    inserted = []
    new_size = 0
    try:
        for upload in uploads:
            filename = upload.filename or ""
            extension = Path(filename).suffix.casefold()
            if extension not in ALLOWED_IMAGE_EXTENSIONS:
                raise ValueError("Unsupported image format: " + Path(filename).name)

            image_id = str(uuid.uuid4())
            dataset_dir = _uuid_path(DATASET_STORAGE_DIR, dataset_id)
            dataset_dir.mkdir(parents=True, exist_ok=True)
            target_path = (dataset_dir / (image_id + extension)).resolve()
            if target_path.parent != dataset_dir:
                raise ValueError("Image upload path is invalid.")

            size = 0
            hasher = hashlib.sha256()
            image_bytes = bytearray()
            created_file = False
            try:
                with target_path.open("xb") as destination:
                    created_file = True
                    while chunk := await upload.read(UPLOAD_CHUNK_SIZE):
                        size += len(chunk)
                        if size > MAX_IMAGE_SIZE:
                            raise ValueError("Each image must be no larger than 20 MiB.")
                        if existing_size + new_size + size > MAX_DATASET_SIZE:
                            raise ValueError("Dataset storage limit of 5 GiB would be exceeded.")
                        image_bytes.extend(chunk)
                        hasher.update(chunk)
                        destination.write(chunk)

                if size == 0:
                    raise ValueError("Image file is empty.")
                image = cv2.imdecode(
                    np.frombuffer(image_bytes, dtype=np.uint8),
                    cv2.IMREAD_UNCHANGED
                )
                if image is None or image.ndim not in {2, 3}:
                    raise ValueError("Uploaded file is not a readable image.")
                height, width = image.shape[:2]
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions exceed the supported limit.")

                digest = hasher.hexdigest()
                duplicate = dataset_images_collection.find_one({
                    "dataset_id": dataset_id,
                    "sha256": digest
                })
                if duplicate:
                    raise ValueError("Duplicate image detected: " + Path(filename).name)

                record = {
                    "id": image_id,
                    "dataset_id": dataset_id,
                    "original_filename": Path(filename).name[:255],
                    "extension": extension,
                    "content_type": upload.content_type or "application/octet-stream",
                    "file_size_bytes": size,
                    "sha256": digest,
                    "width": width,
                    "height": height,
                    "annotated": False,
                    "negative_example": False,
                    "created_at": _utc_now()
                }
                dataset_images_collection.insert_one(record.copy())
                inserted.append(record)
                new_size += size
            except (cv2.error, OSError, ValueError, PyMongoError):
                if created_file:
                    target_path.unlink(missing_ok=True)
                raise

        datasets_collection.update_one(
            {"id": dataset_id},
            {"$set": {"updated_at": _utc_now()}}
        )
        return inserted
    except (cv2.error, OSError, ValueError, PyMongoError):
        for record in inserted:
            image_path = _image_path(dataset_id, record)
            image_path.unlink(missing_ok=True)
            dataset_images_collection.delete_one({"id": record["id"]})
        raise


def add_dataset_class(dataset_id, name):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Class name cannot be empty.")
    if any(item["name"].casefold() == normalized_name.casefold() for item in dataset.get("classes", [])):
        raise ValueError("Class name already exists in this dataset.")

    class_record = {
        "id": len(dataset.get("classes", [])),
        "name": normalized_name
    }
    result = datasets_collection.update_one(
        {"id": dataset_id},
        {"$push": {"classes": class_record}, "$set": {"updated_at": _utc_now()}}
    )
    if result.matched_count == 0:
        return None
    return get_dataset(dataset_id)


def get_image_annotations(dataset_id, image_id):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    image = dataset_images_collection.find_one(
        {"dataset_id": dataset_id, "id": image_id},
        {"_id": 0}
    )
    if image is None:
        return None
    annotation = annotations_collection.find_one(
        {"dataset_id": dataset_id, "image_id": image_id},
        {"_id": 0}
    )
    return annotation or {
        "dataset_id": dataset_id,
        "image_id": image_id,
        "task": dataset["task"],
        "negative_example": False,
        "annotations": []
    }


def save_image_annotations(dataset_id, image_id, data: ImageAnnotationsSave):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    image = dataset_images_collection.find_one(
        {"dataset_id": dataset_id, "id": image_id},
        {"_id": 0}
    )
    if image is None:
        return None
    if data.task != dataset["task"]:
        raise ValueError("Annotation task must match the dataset task.")

    classes = dataset.get("classes", [])
    for annotation in data.annotations:
        if annotation.class_id >= len(classes):
            raise ValueError("Annotation class ID does not exist in this dataset.")
    if data.annotations and dataset["task"] == "detection":
        if any(item.bbox is None for item in data.annotations):
            raise ValueError("Every detection annotation requires a normalized bounding box.")
    if data.annotations and dataset["task"] == "segmentation":
        if any(item.polygon is None for item in data.annotations):
            raise ValueError("Every segmentation annotation requires a normalized polygon.")

    now = _utc_now()
    record = {
        "dataset_id": dataset_id,
        "image_id": image_id,
        "task": data.task,
        "negative_example": data.negative_example,
        "annotations": [item.model_dump() for item in data.annotations],
        "updated_at": now
    }
    annotations_collection.replace_one(
        {"dataset_id": dataset_id, "image_id": image_id},
        record,
        upsert=True
    )
    dataset_images_collection.update_one(
        {"dataset_id": dataset_id, "id": image_id},
        {"$set": {
            "annotated": bool(data.annotations) or data.negative_example,
            "negative_example": data.negative_example,
            "annotation_count": len(data.annotations)
        }}
    )
    datasets_collection.update_one({"id": dataset_id}, {"$set": {"updated_at": now}})
    return record


def delete_dataset_image(dataset_id, image_id):
    image = dataset_images_collection.find_one(
        {"dataset_id": dataset_id, "id": image_id},
        {"_id": 0}
    )
    if image is None:
        return False
    path = _image_path(dataset_id, image)
    if path.exists():
        path.unlink()
    dataset_images_collection.delete_one({"dataset_id": dataset_id, "id": image_id})
    annotations_collection.delete_one({"dataset_id": dataset_id, "image_id": image_id})
    return True


def validate_dataset(dataset_id):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    images = list(
        dataset_images_collection.find({"dataset_id": dataset_id}, {"_id": 0})
    )
    classes = dataset.get("classes", [])
    image_ids = {image["id"] for image in images}
    annotations = list(
        annotations_collection.find({"dataset_id": dataset_id}, {"_id": 0})
    )
    annotations_by_image = {
        item["image_id"]: item
        for item in annotations
        if isinstance(item, dict) and isinstance(item.get("image_id"), str)
    }
    errors = []
    warnings = []
    missing_annotations = []
    invalid_annotations = []
    hashes = Counter(image.get("sha256") for image in images)
    duplicate_count = sum(count - 1 for count in hashes.values() if count > 1)
    distinct_image_groups = sum(1 for digest in hashes if digest)

    if not images:
        errors.append("Dataset has no uploaded images.")
    if not classes:
        errors.append("Dataset has no class labels.")
    if dataset.get("task") in {"detection", "segmentation"} and distinct_image_groups < 3:
        errors.append("At least three distinct image groups are required for train/validation/test splits.")

    for image in images:
        try:
            image_path = _image_path(dataset_id, image)
            if not image_path.is_file():
                errors.append("Image file is missing: " + image.get("original_filename", image["id"]))
                continue
            decoded = cv2.imdecode(
                np.fromfile(str(image_path), dtype=np.uint8),
                cv2.IMREAD_UNCHANGED
            )
            if decoded is None:
                errors.append("Image file is corrupt: " + image.get("original_filename", image["id"]))
        except (OSError, ValueError):
            errors.append("Image could not be validated: " + image.get("original_filename", image["id"]))

        annotation_doc = annotations_by_image.get(image["id"])
        if annotation_doc is None:
            if not image.get("negative_example"):
                missing_annotations.append(image["id"])
            continue
        if annotation_doc.get("task") != dataset.get("task"):
            invalid_annotations.append(image["id"])
            continue
        document_items = annotation_doc.get("annotations", [])
        if not isinstance(document_items, list):
            invalid_annotations.append(image["id"])
            continue
        for item in document_items:
            if not isinstance(item, dict):
                invalid_annotations.append(image["id"])
                break
            if not isinstance(item.get("class_id"), int) or not (
                0 <= item["class_id"] < len(classes)
            ):
                invalid_annotations.append(image["id"])
                break

    if missing_annotations:
        errors.append(str(len(missing_annotations)) + " image(s) need annotations or an explicit negative-image label.")
    if invalid_annotations:
        errors.append(str(len(set(invalid_annotations))) + " image(s) have invalid annotations.")
    if duplicate_count:
        warnings.append(str(duplicate_count) + " duplicate image(s) detected; identical hashes will stay in one split.")

    class_distribution = {item["id"]: 0 for item in classes}
    annotated_count = sum(
        bool(image.get("annotated") or image.get("negative_example"))
        for image in images
    )
    for annotation_doc in annotations:
        image_id = annotation_doc.get("image_id") if isinstance(annotation_doc, dict) else None
        if image_id not in image_ids:
            warnings.append("Orphan annotations exist for deleted images.")
            continue
        annotation_items = annotation_doc.get("annotations", [])
        if not isinstance(annotation_items, list):
            continue
        for item in annotation_items:
            if not isinstance(item, dict):
                continue
            class_id = item.get("class_id")
            if isinstance(class_id, int) and class_id in class_distribution:
                class_distribution[class_id] += 1

    status = "invalid" if errors else "valid_with_warnings" if warnings else "valid"
    return {
        "dataset_id": dataset_id,
        "status": status,
        "can_split": not errors and dataset.get("task") in {"detection", "segmentation"},
        "task": dataset.get("task"),
        "total_images": len(images),
        "annotated_images": annotated_count,
        "unannotated_images": len(images) - annotated_count,
        "class_count": len(classes),
        "class_distribution": class_distribution,
        "invalid_annotations": len(set(invalid_annotations)),
        "missing_annotations": len(missing_annotations),
        "duplicate_images": duplicate_count,
        "errors": errors,
        "warnings": warnings
    }


def split_dataset(dataset_id, request: DatasetSplitRequest):
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    if dataset.get("task") == "ocr":
        raise ValueError("OCR datasets require a separate OCR-specific training/splitting adapter.")

    validation = validate_dataset(dataset_id)
    if not validation["can_split"]:
        raise ValueError("Dataset validation failed: " + " ".join(validation["errors"]))

    images = list(
        dataset_images_collection.find({"dataset_id": dataset_id}, {"_id": 0})
    )
    annotations = list(
        annotations_collection.find({"dataset_id": dataset_id}, {"_id": 0})
    )
    annotations_by_image = {item["image_id"]: item for item in annotations}
    groups_by_hash = defaultdict(list)
    for image in images:
        groups_by_hash[image["sha256"]].append(image)
    groups = list(groups_by_hash.values())
    if len(groups) < 3:
        raise ValueError("At least three distinct image groups are required for train/validation/test splits.")
    random.Random(request.random_seed).shuffle(groups)

    counts = {
        "train": 0,
        "val": 0,
        "test": 0
    }
    assignments = {"train": [], "val": [], "test": []}
    targets = {
        "train": len(images) * request.training_percent / 100,
        "val": len(images) * request.validation_percent / 100
    }
    for group in groups:
        split_name = (
            "train" if counts["train"] < targets["train"]
            else "val" if counts["val"] < targets["val"]
            else "test"
        )
        assignments[split_name].extend(group)
        counts[split_name] += len(group)

    version_id = str(uuid.uuid4())
    version_number = dataset_versions_collection.count_documents({"dataset_id": dataset_id}) + 1
    version_name = request.version_name or ("v" + str(version_number))
    version_root = (
        _uuid_path(DATASET_STORAGE_DIR, dataset_id) / "versions" / version_id
    ).resolve()
    dataset_root = _uuid_path(DATASET_STORAGE_DIR, dataset_id)
    if dataset_root not in version_root.parents:
        raise ValueError("Dataset version path escapes the dataset storage directory.")

    try:
        for split_name, split_images in assignments.items():
            images_dir = version_root / "images" / split_name
            labels_dir = version_root / "labels" / split_name
            images_dir.mkdir(parents=True, exist_ok=True)
            labels_dir.mkdir(parents=True, exist_ok=True)
            for image in split_images:
                source = _image_path(dataset_id, image)
                target_image = images_dir / (image["id"] + image["extension"])
                shutil.copy2(source, target_image)
                annotation_doc = annotations_by_image.get(image["id"], {})
                label_path = labels_dir / (image["id"] + ".txt")
                lines = []
                for item in annotation_doc.get("annotations", []):
                    class_id = item["class_id"]
                    if dataset["task"] == "detection":
                        values = item["bbox"]
                    else:
                        values = item["polygon"]
                    lines.append(
                        str(class_id) + " " + " ".join(
                            format(value, ".8g") for value in values
                        )
                    )
                label_path.write_text(
                    "\n".join(lines) + ("\n" if lines else ""),
                    encoding="utf-8"
                )

        names = {
            item["id"]: item["name"]
            for item in dataset.get("classes", [])
        }
        yaml = [
            "path: " + json.dumps(version_root.as_posix()),
            "train: images/train",
            "val: images/val",
            "test: images/test",
            "nc: " + str(len(names)),
            "names:"
        ]
        yaml.extend(
            "  " + str(class_id) + ": " + json.dumps(name, ensure_ascii=False)
            for class_id, name in sorted(names.items())
        )
        yaml_path = version_root / "data.yaml"
        yaml_path.write_text("\n".join(yaml) + "\n", encoding="utf-8")

        now = _utc_now()
        version = {
            "id": version_id,
            "dataset_id": dataset_id,
            "name": version_name,
            "format": "yolo",
            "task": dataset["task"],
            "random_seed": request.random_seed,
            "split_percentages": {
                "training": request.training_percent,
                "validation": request.validation_percent,
                "testing": request.testing_percent
            },
            "split_counts": counts,
            "images_by_split": {
                key: [item["id"] for item in value]
                for key, value in assignments.items()
            },
            "data_yaml_ref": (
                Path("datasets") / dataset_id / "versions" / version_id / "data.yaml"
            ).as_posix(),
            "created_at": now
        }
        dataset_versions_collection.insert_one(version.copy())
        update_result = datasets_collection.update_one(
            {"id": dataset_id},
            {"$set": {
                "latest_version_id": version_id,
                "updated_at": now
            }}
        )
        if update_result.matched_count == 0:
            dataset_versions_collection.delete_one({"id": version_id})
            raise ValueError("Dataset was removed while its version was being created.")
        return version
    except (OSError, PyMongoError, ValueError):
        dataset_versions_collection.delete_one({"id": version_id})
        if version_root.exists():
            shutil.rmtree(version_root)
        raise


def list_dataset_versions(dataset_id):
    if get_dataset(dataset_id) is None:
        return None
    return list(
        dataset_versions_collection.find({"dataset_id": dataset_id}, {"_id": 0})
        .sort("created_at", -1)
    )
