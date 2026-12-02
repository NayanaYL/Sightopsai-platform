import unittest
from unittest.mock import patch

from app.schemas.inspection import InspectionConfigurationSave
from app.schemas.project import ProjectUpdate
from app.services.inspection_config_service import (
    get_project_inspection_configurations,
    save_inspection_configuration,
    validate_inspection_configuration
)
from app.services.project_service import update_project


class FakeProjectsCollection:
    def __init__(self, project):
        self.project = project

    def find_one(self, query, projection=None):
        if query.get("id") != self.project["id"]:
            return None
        return self.project.copy()

    def update_one(self, query, update):
        if query.get("id") != self.project["id"]:
            return type("UpdateResult", (), {"matched_count": 0})()
        self.project.update(update["$set"])
        return type("UpdateResult", (), {"matched_count": 1})()


class InspectionConfigServiceTests(unittest.TestCase):
    def setUp(self):
        self.project = {
            "id": "project-1",
            "name": "Assembly inspection",
            "domain": "Automotive",
            "inspection_type": "",
            "inspection_configurations": [{
                "domain": "Food & Pharma",
                "category": "label_inspection",
                "methods": []
            }]
        }
        self.collection = FakeProjectsCollection(self.project)
        self.collection_patch = patch(
            "app.services.inspection_config_service.projects_collection",
            self.collection
        )
        self.collection_patch.start()
        self.addCleanup(self.collection_patch.stop)

    def test_saving_configuration_preserves_other_domain_groups_and_is_retrievable(self):
        data = InspectionConfigurationSave(
            domain="Automotive",
            category="general",
            methods=[{
                "method_id": "automotive.ocr",
                "parameters": {"expected_text": "PART-007"}
            }]
        )

        self.assertEqual(validate_inspection_configuration(data), [])
        saved = save_inspection_configuration("project-1", data)
        retrieved = get_project_inspection_configurations(self.project)

        self.assertEqual(saved["inspection_type"], "OCR")
        self.assertEqual(len(retrieved["configurations"]), 2)
        self.assertEqual(
            retrieved["configurations"][0]["domain"],
            "Food & Pharma"
        )
        self.assertEqual(
            retrieved["configurations"][1]["methods"][0]["parameters"]["expected_text"],
            "PART-007"
        )

    def test_server_rejects_methods_incompatible_with_domain(self):
        data = InspectionConfigurationSave(
            domain="Automotive",
            category="general",
            methods=[{
                "method_id": "pcb.component_count",
                "parameters": {"required_classes": ["capacitor"]}
            }]
        )

        self.assertTrue(validate_inspection_configuration(data))

    def test_pcb_side_methods_are_strict_and_multiple_top_methods_are_allowed(self):
        valid_top = InspectionConfigurationSave(
            domain="PCB / PCBA",
            category="top_side",
            methods=[
                {
                    "method_id": "pcb.top.presence_absence",
                    "parameters": {"required_classes": ["resistor"]}
                },
                {
                    "method_id": "pcb.top.polarity_check",
                    "parameters": {"required_classes": ["diode"]}
                }
            ]
        )
        invalid_top = InspectionConfigurationSave(
            domain="PCB / PCBA",
            category="top_side",
            methods=[{
                "method_id": "pcb.bottom.solder_bridge",
                "parameters": {}
            }]
        )
        invalid_bottom = InspectionConfigurationSave(
            domain="PCB / PCBA",
            category="bottom_side",
            methods=[{
                "method_id": "pcb.top.presence_absence",
                "parameters": {"required_classes": ["resistor"]}
            }]
        )

        self.assertEqual(validate_inspection_configuration(valid_top), [])
        self.assertTrue(validate_inspection_configuration(invalid_top))
        self.assertTrue(validate_inspection_configuration(invalid_bottom))

    def test_saving_new_side_configuration_archives_incompatible_legacy_methods(self):
        project = {
            "id": "pcb-project",
            "domain": "PCB / PCBA",
            "inspection_configurations": [{
                "domain": "PCB / PCBA",
                "category": "top_side",
                "methods": [{
                    "method_id": "pcb.solder_inspection",
                    "name": "Solder joint inspection",
                    "parameters": {"confidence_threshold": 0.6}
                }]
            }]
        }
        collection = FakeProjectsCollection(project)
        data = InspectionConfigurationSave(
            domain="PCB / PCBA",
            category="top_side",
            methods=[{
                "method_id": "pcb.top.presence_absence",
                "parameters": {"required_classes": ["resistor"]}
            }]
        )

        with patch("app.services.inspection_config_service.projects_collection", collection):
            saved = save_inspection_configuration("pcb-project", data)

        self.assertEqual(
            saved["configurations"][0]["archived_methods"][0]["method_id"],
            "pcb.solder_inspection"
        )

    def test_domain_change_archives_a_legacy_singular_inspection(self):
        project = {
            "id": "legacy-project",
            "domain": "Automotive",
            "inspection_type": "OCR",
            "inspection_configurations": []
        }
        collection = FakeProjectsCollection(project)

        with patch("app.services.project_service.projects_collection", collection):
            updated = update_project(
                "legacy-project",
                ProjectUpdate(domain="PCB / PCBA")
            )

        self.assertEqual(updated["domain"], "PCB / PCBA")
        legacy = updated["inspection_configurations"][0]
        self.assertEqual(legacy["domain"], "Automotive")
        self.assertEqual(legacy["methods"][0]["method_id"], "automotive.ocr")
        self.assertTrue(legacy["methods"][0]["legacy_migration"])


if __name__ == "__main__":
    unittest.main()
