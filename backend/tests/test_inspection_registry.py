import unittest

from app.services.inspection_registry import (
    get_domains,
    get_inspection,
    get_inspections,
    validate_method_parameters
)


def defaults_for(inspection_id):
    inspection = get_inspection(inspection_id)
    return {
        field["key"]: field.get("default")
        for field in inspection["configuration_schema"]
    }


class InspectionRegistryTests(unittest.TestCase):
    def test_all_supported_domains_are_selectable(self):
        self.assertEqual(
            {domain["name"] for domain in get_domains()},
            {"Automotive", "PCB / PCBA", "Food & Pharma"}
        )

    def test_methods_are_filtered_by_domain_and_category(self):
        pcb_top = get_inspections("pcb-pcba", "top_side")
        pcb_bottom = get_inspections("PCB / PCBA", "bottom_side")
        food_labels = get_inspections("food-pharma", "label_inspection")
        food_packaging = get_inspections("food-pharma", "packaging_inspection")

        self.assertEqual(
            {method["name"] for method in pcb_top},
            {
                "Presence / Absence",
                "Polarity Check",
                "Reversed Components",
                "Foreign Object Debris (FOD)",
                "Wrong Component Placement"
            }
        )
        self.assertEqual(
            {method["name"] for method in pcb_bottom},
            {"Solder Bridge", "Pinhole", "Excess Solder", "Solder Balls", "Solder Particles"}
        )
        self.assertEqual(len(pcb_top), 5)
        self.assertEqual(len(pcb_bottom), 5)
        self.assertFalse(
            {method["id"] for method in pcb_top}
            & {method["id"] for method in pcb_bottom}
        )
        self.assertIn("food.batch_number", {method["id"] for method in food_labels})
        self.assertNotIn("food.batch_number", {method["id"] for method in food_packaging})
        self.assertIn("food.packaging_defect", {method["id"] for method in food_packaging})

    def test_pcb_methods_expose_only_relevant_configuration_fields(self):
        presence = get_inspection("pcb.top.presence_absence")
        reversed_components = get_inspection("pcb.top.reversed_components")
        placement = get_inspection("pcb.top.wrong_component_placement")
        solder = get_inspection("pcb.bottom.solder_bridge")

        presence_keys = {field["key"] for field in presence["configuration_schema"]}
        reversed_keys = {
            field["key"] for field in reversed_components["configuration_schema"]
        }
        placement_keys = {field["key"] for field in placement["configuration_schema"]}
        solder_keys = {field["key"] for field in solder["configuration_schema"]}

        self.assertIn("expected_count", presence_keys)
        self.assertNotIn("expected_orientation", presence_keys)
        self.assertIn("expected_orientation", reversed_keys)
        self.assertIn("reference_image", placement_keys)
        self.assertIn("maximum_allowed_defects", solder_keys)
        self.assertIn("confidence_threshold", solder_keys)
        self.assertNotIn("required_classes", solder_keys)

    def test_ocr_configuration_requires_a_match_rule_and_valid_regex(self):
        inspection_id = "automotive.ocr"
        parameters = defaults_for(inspection_id)

        self.assertTrue(validate_method_parameters(get_inspection(inspection_id), parameters))

        parameters["expected_text"] = "PART-123"
        self.assertEqual(
            validate_method_parameters(get_inspection(inspection_id), parameters),
            []
        )

        parameters["regex"] = "["
        self.assertIn(
            "Regular expression is invalid.",
            validate_method_parameters(get_inspection(inspection_id), parameters)
        )

    def test_detection_requires_classes_but_not_unavailable_weights(self):
        inspection_id = "automotive.presence_absence"
        inspection = get_inspection(inspection_id)
        parameters = defaults_for(inspection_id)

        self.assertTrue(validate_method_parameters(inspection, parameters))
        parameters["required_classes"] = ["bolt"]
        self.assertEqual(validate_method_parameters(inspection, parameters), [])
        self.assertFalse(inspection["execution_ready"])
        self.assertEqual(inspection["implementation_status"], "Model Required")

    def test_physical_measurement_requires_calibration(self):
        inspection_id = "automotive.measurements"
        inspection = get_inspection(inspection_id)
        parameters = defaults_for(inspection_id)
        parameters.update({"expected_value": 10, "unit": "mm"})

        self.assertTrue(validate_method_parameters(inspection, parameters))
        parameters["pixels_per_mm"] = 2.5
        self.assertEqual(validate_method_parameters(inspection, parameters), [])

    def test_food_date_configuration_checks_the_declared_format(self):
        inspection_id = "food.manufacturing_date"
        inspection = get_inspection(inspection_id)
        parameters = defaults_for(inspection_id)
        parameters["expected_value"] = "2026-12-02"

        self.assertEqual(validate_method_parameters(inspection, parameters), [])
        parameters["expected_value"] = "02/12/2026"
        self.assertIn(
            "Expected date does not match the configured date format.",
            validate_method_parameters(inspection, parameters)
        )

    def test_invalid_roi_and_malformed_numeric_values_return_validation_errors(self):
        inspection_id = "automotive.presence_absence"
        inspection = get_inspection(inspection_id)
        parameters = defaults_for(inspection_id)
        parameters.update({
            "required_classes": ["bolt"],
            "minimum_count": "many",
            "maximum_count": "few",
            "roi_x": 10,
            "roi_width": 0
        })

        errors = validate_method_parameters(inspection, parameters)
        self.assertTrue(any("must be an integer" in error for error in errors))
        self.assertIn("ROI requires left, top, width, and height values.", errors)


if __name__ == "__main__":
    unittest.main()
