import unittest

from app.engines.inspection_rules import (
    evaluate_defect_result,
    evaluate_measurement_result,
    evaluate_ocr_result,
    evaluate_presence_result
)


class InspectionRuleTests(unittest.TestCase):
    def test_ocr_requires_expected_text_and_confidence(self):
        parameters = {
            "expected_text": "LOT-47",
            "min_confidence": 0.8,
            "case_sensitive": False
        }

        passed = evaluate_ocr_result("lot-47", 0.92, parameters)
        failed = evaluate_ocr_result("LOT-48", 0.92, parameters)
        low_confidence = evaluate_ocr_result("LOT-47", 0.6, parameters)

        self.assertEqual(passed["status"], "PASS")
        self.assertEqual(failed["status"], "FAIL")
        self.assertEqual(low_confidence["status"], "FAIL")

    def test_presence_rules_check_required_unexpected_and_count(self):
        parameters = {
            "required_classes": ["bolt"],
            "optional_classes": ["washer"],
            "expected_count": 2,
            "confidence_threshold": 0.7,
            "detect_missing": True,
            "detect_unexpected": True
        }

        passed = evaluate_presence_result([
            {"class_name": "bolt", "confidence": 0.95, "box": [1, 2, 3, 4]},
            {"class_name": "washer", "confidence": 0.9, "box": [5, 6, 7, 8]}
        ], parameters)
        failed = evaluate_presence_result([
            {"class_name": "nut", "confidence": 0.95, "box": [1, 2, 3, 4]}
        ], parameters)

        self.assertEqual(passed["status"], "PASS")
        self.assertEqual(failed["status"], "FAIL")
        self.assertIn("nut", failed["observed"]["counts"])

    def test_defect_acceptance_and_measurement_tolerance(self):
        defect_parameters = {
            "defect_classes": ["scratch"],
            "confidence_threshold": 0.6,
            "minimum_defect_area": 5,
            "maximum_allowed_defects": 1,
            "acceptance_rule": "at_most_maximum"
        }
        defect_result = evaluate_defect_result([
            {"class_name": "scratch", "confidence": 0.9, "area": 10}
        ], defect_parameters)
        measurement_result = evaluate_measurement_result(10.4, {
            "unit": "pixels",
            "expected_value": 10,
            "minimum_tolerance": 0.5,
            "maximum_tolerance": 0.5
        })

        self.assertEqual(defect_result["status"], "PASS")
        self.assertEqual(measurement_result["status"], "PASS")

    def test_physical_measurement_without_calibration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid pixels-per-millimeter calibration"):
            evaluate_measurement_result(10, {
                "unit": "mm",
                "expected_value": 10,
                "minimum_tolerance": 0,
                "maximum_tolerance": 0
            })


if __name__ == "__main__":
    unittest.main()
