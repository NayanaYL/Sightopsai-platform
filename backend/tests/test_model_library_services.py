import asyncio
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
from unittest.mock import patch

from app.schemas.model_library import (
    DatasetCreate,
    ModelImportMetadata,
    ProjectModelConfigurationSave
)
from app.services import dataset_service, model_library_service


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = {
            document["id"]: document.copy()
            for document in documents or []
        }

    def find_one(self, query, projection=None):
        document = self.documents.get(query.get("id"))
        if document is None:
            return None
        return document.copy()

    def insert_one(self, document):
        self.documents[document["id"]] = document.copy()

    def update_one(self, query, update):
        document = self.documents.get(query.get("id"))
        if document is None:
            return type("UpdateResult", (), {"matched_count": 0})()
        document.update(update.get("$set", {}))
        return type("UpdateResult", (), {"matched_count": 1})()

    def delete_one(self, query):
        self.documents.pop(query.get("id"), None)

    def delete_many(self, query):
        return None


class FakeModelCollection:
    def __init__(self):
        self.documents = []

    def find_one(self, query, projection=None):
        return next(
            (
                document.copy()
                for document in self.documents
                if all(
                    document.get(key) == value
                    for key, value in query.items()
                    if not (isinstance(value, dict) and "$ne" in value)
                )
            ),
            None
        )

    def insert_one(self, document):
        self.documents.append(document.copy())


class FakeUpload:
    filename = "untrusted.pt"

    def __init__(self, value):
        self.value = BytesIO(value)

    async def read(self, size):
        return self.value.read(size)


class ModelLibraryServiceTests(unittest.TestCase):
    def test_dataset_registry_rejects_methods_from_the_other_pcb_side(self):
        data = DatasetCreate(
            name="Top-side board images",
            domain="PCB / PCBA",
            inspection_category="top_side",
            inspection_methods=["pcb.bottom.solder_bridge"],
            task="detection"
        )

        errors = dataset_service.validate_dataset_metadata(data)

        self.assertTrue(any("incompatible with the selected category" in error for error in errors))

    def test_project_model_configuration_rejects_inactive_side_method(self):
        project = {
            "id": "project-1",
            "domain": "PCB / PCBA",
            "inspection_category": "top_side",
            "inspection_methods": ["pcb.top.presence_absence"]
        }
        data = ProjectModelConfigurationSave(methods=[{
            "inspection_method_id": "pcb.bottom.solder_bridge",
            "engine_ids": ["yolo"],
            "model_ids": [],
            "decision_strategy": "primary",
            "primary_engine_id": "yolo"
        }])

        with patch.object(model_library_service, "get_registered_model", return_value=None):
            errors = model_library_service.validate_project_model_configuration(project, data)

        self.assertTrue(any("not selected for this project" in error for error in errors))

    def test_model_metadata_rejects_domain_and_method_mismatch(self):
        metadata = ModelImportMetadata(
            name="PCB detector",
            version="1",
            architecture="YOLO",
            task="detection",
            supported_domain="Automotive",
            supported_inspection_methods=["pcb.bottom.solder_bridge"]
        )

        self.assertTrue(model_library_service.validate_model_metadata(metadata))

    def test_imported_weights_remain_quarantined_and_are_not_loaded(self):
        metadata = ModelImportMetadata(
            name="Untrusted checkpoint",
            version="1",
            architecture="YOLO",
            task="detection",
            supported_domain="PCB / PCBA",
            supported_inspection_methods=["pcb.top.presence_absence"]
        )
        collection = FakeModelCollection()
        checkpoint_bytes = b"\x80\x04untrusted-checkpoint"

        with tempfile.TemporaryDirectory() as storage:
            with (
                patch.object(model_library_service, "MODEL_STORAGE_DIR", Path(storage)),
                patch.object(model_library_service, "ai_models_collection", collection)
            ):
                imported = asyncio.run(
                    model_library_service.import_trained_model(
                        metadata,
                        FakeUpload(checkpoint_bytes),
                        "operator-1"
                    )
                )
                stored_file = Path(storage) / (imported["id"] + ".pt")
                self.assertEqual(stored_file.read_bytes(), checkpoint_bytes)

        self.assertEqual(imported["trust_status"], "quarantined")
        self.assertFalse(imported["execution_ready"])
        self.assertEqual(imported["imported_by"], "operator-1")

    def test_dataset_creation_persists_side_specific_metadata(self):
        data = DatasetCreate(
            name="Solder bridge training set",
            domain="PCB / PCBA",
            inspection_category="bottom_side",
            inspection_methods=["pcb.bottom.solder_bridge", "pcb.bottom.pinhole"],
            task="detection"
        )
        collection = FakeCollection()
        with tempfile.TemporaryDirectory() as storage:
            with (
                patch.object(dataset_service, "DATASET_STORAGE_DIR", Path(storage)),
                patch.object(dataset_service, "datasets_collection", collection)
            ):
                saved = dataset_service.create_dataset(data, "operator-1")

        self.assertEqual(saved["inspection_category"], "bottom_side")
        self.assertEqual(
            saved["inspection_methods"],
            ["pcb.bottom.solder_bridge", "pcb.bottom.pinhole"]
        )
        self.assertEqual(collection.documents[saved["id"]]["created_by"], "operator-1")


if __name__ == "__main__":
    unittest.main()
