from copy import deepcopy
from datetime import datetime
import json
import math
import re


AUTOMOTIVE = "Automotive"
PCB = "PCB / PCBA"
FOOD = "Food & Pharma"


def _field(
    key,
    label,
    field_type="text",
    default="",
    required=False,
    options=None,
    minimum=None,
    maximum=None,
    help_text=""
):
    result = {
        "key": key,
        "label": label,
        "type": field_type,
        "default": default,
        "required": required,
        "help_text": help_text
    }
    if options is not None:
        result["options"] = options
    if minimum is not None:
        result["minimum"] = minimum
    if maximum is not None:
        result["maximum"] = maximum
    return result


ROI_FIELDS = [
    _field("roi_x", "ROI left (pixels)", "number", None, minimum=0),
    _field("roi_y", "ROI top (pixels)", "number", None, minimum=0),
    _field("roi_width", "ROI width (pixels)", "number", None, minimum=0),
    _field("roi_height", "ROI height (pixels)", "number", None, minimum=0)
]

OCR_FIELDS = [
    _field("engine", "OCR engine", "select", "EasyOCR", options=["EasyOCR", "Tesseract"]),
    _field("language", "Recognition language", default="en", required=True),
    _field("expected_text", "Expected text"),
    _field("expected_serial_number", "Expected serial number"),
    _field("regex", "Regular expression"),
    _field("min_confidence", "Minimum confidence", "number", 0.5, minimum=0, maximum=1),
    _field("character_whitelist", "Character whitelist"),
    _field("character_blacklist", "Character blacklist"),
    _field("case_sensitive", "Case-sensitive comparison", "boolean", False),
    _field(
        "preprocessing",
        "Image preprocessing",
        "multiselect",
        [],
        options=[
            "grayscale", "noise_reduction", "gaussian_blur", "thresholding",
            "adaptive_thresholding", "contrast_enhancement", "sharpening",
            "resizing", "rotation"
        ]
    ),
    *ROI_FIELDS
]

DETECTION_FIELDS = [
    _field("model", "Model name or project-specific weights path"),
    _field("required_classes", "Required object classes", "multiselect", [], required=True, options=[]),
    _field("optional_classes", "Optional object classes", "multiselect", [], options=[]),
    _field("expected_count", "Expected object count", "integer", None, minimum=0),
    _field("minimum_count", "Minimum object count", "integer", None, minimum=0),
    _field("maximum_count", "Maximum object count", "integer", None, minimum=0),
    _field("confidence_threshold", "Confidence threshold", "number", 0.5, minimum=0, maximum=1),
    _field("iou_threshold", "IoU threshold", "number", 0.45, minimum=0, maximum=1),
    _field("detect_missing", "Fail when required objects are missing", "boolean", True),
    _field("detect_unexpected", "Fail when unexpected objects are detected", "boolean", True),
    _field("reference_image", "Reference image identifier or path"),
    _field("expected_locations", "Expected component locations (JSON)"),
    _field(
        "expected_orientation",
        "Expected orientation",
        "select",
        "any",
        options=["any", "0", "90", "180", "270"]
    ),
    _field(
        "expected_polarity",
        "Expected polarity",
        "select",
        "any",
        options=["any", "positive", "negative", "pin_1"]
    ),
    *ROI_FIELDS
]

DEFECT_CLASSES = [
    "scratches", "cracks", "dents", "surface_damage", "deformation",
    "missing_material", "discoloration", "broken_components", "manufacturing_abnormalities"
]

DEFECT_FIELDS = [
    _field("model", "Defect model name or weights path"),
    _field("defect_classes", "Defect categories", "multiselect", [], required=True, options=DEFECT_CLASSES),
    _field("confidence_threshold", "Confidence threshold", "number", 0.5, minimum=0, maximum=1),
    _field("maximum_allowed_defects", "Maximum allowed defect count", "integer", 0, minimum=0),
    _field("minimum_defect_area", "Minimum defect area (pixels)", "number", 0, minimum=0),
    _field(
        "acceptance_rule",
        "Acceptance rule",
        "select",
        "at_most_maximum",
        options=["at_most_maximum", "zero_defects"]
    ),
    *ROI_FIELDS
]

FOD_FIELDS = [
    _field("model", "Model name or project-specific weights path"),
    _field(
        "defect_classes",
        "Foreign object categories",
        "multiselect",
        [],
        required=True,
        options=["foreign_object", "unnecessary_material", "visible_contamination"]
    ),
    _field("confidence_threshold", "Confidence threshold", "number", 0.5, minimum=0, maximum=1),
    _field("maximum_allowed_defects", "Maximum allowed objects", "integer", 0, minimum=0),
    _field(
        "acceptance_rule",
        "Acceptance rule",
        "select",
        "at_most_maximum",
        options=["at_most_maximum", "zero_defects"]
    ),
    *ROI_FIELDS
]

SOLDER_DEFECT_FIELDS = [
    _field("model", "PCB solder model name or project-specific weights path"),
    _field("confidence_threshold", "Confidence threshold", "number", 0.5, minimum=0, maximum=1),
    _field("maximum_allowed_defects", "Maximum allowed defect count", "integer", 0, minimum=0),
    _field("minimum_defect_area", "Minimum defect area (pixels)", "number", 0, minimum=0),
    _field(
        "acceptance_rule",
        "Acceptance rule",
        "select",
        "at_most_maximum",
        options=["at_most_maximum", "zero_defects"]
    ),
    _field("reference_image", "Reference image identifier or path"),
    *ROI_FIELDS
]

PCB_MODEL_FIELD = _field("model", "Model name or project-specific weights path")
PCB_CONFIDENCE_FIELD = _field(
    "confidence_threshold", "Confidence threshold", "number", 0.5, minimum=0, maximum=1
)
PCB_CLASS_FIELD = _field(
    "required_classes", "Required component classes", "multiselect", [],
    required=True, options=[]
)
PCB_REFERENCE_FIELD = _field("reference_image", "Reference image identifier or path")

PCB_PRESENCE_FIELDS = [
    PCB_MODEL_FIELD,
    PCB_CLASS_FIELD,
    _field("optional_classes", "Optional component classes", "multiselect", [], options=[]),
    _field("expected_count", "Expected component count", "integer", None, minimum=0),
    _field("minimum_count", "Minimum component count", "integer", None, minimum=0),
    _field("maximum_count", "Maximum component count", "integer", None, minimum=0),
    PCB_CONFIDENCE_FIELD,
    _field("iou_threshold", "IoU threshold", "number", 0.45, minimum=0, maximum=1),
    _field("detect_missing", "Fail when required components are missing", "boolean", True),
    _field("detect_unexpected", "Fail when unexpected components are detected", "boolean", True),
    *ROI_FIELDS
]

PCB_POLARITY_FIELDS = [
    PCB_MODEL_FIELD,
    PCB_CLASS_FIELD,
    _field(
        "expected_polarity", "Expected polarity", "select", "any",
        options=["any", "positive", "negative", "pin_1"]
    ),
    PCB_CONFIDENCE_FIELD,
    PCB_REFERENCE_FIELD,
    *ROI_FIELDS
]

PCB_REVERSED_FIELDS = [
    PCB_MODEL_FIELD,
    PCB_CLASS_FIELD,
    _field(
        "expected_orientation", "Expected orientation", "select", "any",
        options=["any", "0", "90", "180", "270"]
    ),
    PCB_CONFIDENCE_FIELD,
    PCB_REFERENCE_FIELD,
    *ROI_FIELDS
]

PCB_WRONG_PLACEMENT_FIELDS = [
    PCB_MODEL_FIELD,
    PCB_CLASS_FIELD,
    _field("expected_count", "Expected component count", "integer", None, minimum=0),
    PCB_CONFIDENCE_FIELD,
    _field("iou_threshold", "IoU threshold", "number", 0.45, minimum=0, maximum=1),
    PCB_REFERENCE_FIELD,
    _field("expected_locations", "Expected component locations (JSON)"),
    *ROI_FIELDS
]

MEASUREMENT_FIELDS = [
    _field(
        "measurement_type",
        "Measurement type",
        "select",
        "length",
        options=[
            "length", "width", "height", "radius", "diameter", "circumference",
            "area", "distance_between_objects", "object_count"
        ]
    ),
    _field("unit", "Measurement unit", "select", "pixels", options=["pixels", "mm", "cm"]),
    _field("expected_value", "Expected measurement", "number", None, required=True, minimum=0),
    _field("minimum_tolerance", "Minimum tolerance", "number", 0, minimum=0),
    _field("maximum_tolerance", "Maximum tolerance", "number", 0, minimum=0),
    _field("reference_width", "Reference object width", "number", None, minimum=0),
    _field("reference_height", "Reference object height", "number", None, minimum=0),
    _field("pixels_per_mm", "Pixels per millimeter calibration", "number", None, minimum=0),
    _field("contour_threshold", "Contour detection threshold", "number", 127, minimum=0, maximum=255),
    _field("camera_calibration", "Camera calibration parameters (JSON)"),
    *ROI_FIELDS
]

BARCODE_FIELDS = [
    _field(
        "barcode_format",
        "Barcode format",
        "select",
        "any",
        options=["any", "EAN-13", "UPC-A", "Code 128", "QR"]
    ),
    _field("expected_value", "Expected barcode or QR value", required=True),
    _field("confidence_threshold", "Minimum confidence", "number", 0.5, minimum=0, maximum=1),
    _field("require_checksum", "Require valid checksum where supported", "boolean", True),
    *ROI_FIELDS
]

DATE_FIELDS = OCR_FIELDS + [
    _field("expected_value", "Expected date", required=True),
    _field("date_format", "Date format", default="%Y-%m-%d", required=True)
]

DOMAINS = [
    {
        "id": "automotive",
        "name": AUTOMOTIVE,
        "description": "Components, assemblies, manufactured parts and engraved or printed identifiers.",
        "categories": [
            {"id": "general", "name": "Inspection Methods", "description": "Select one or more compatible methods."}
        ]
    },
    {
        "id": "pcb-pcba",
        "name": PCB,
        "description": "Printed circuit boards and assembled circuit board inspection.",
        "categories": [
            {"id": "top_side", "name": "Top-side Inspection", "description": "Configure inspection for the board's top side."},
            {
                "id": "bottom_side",
                "name": "Bottom-side Inspection",
                "description": "Configure solder-defect inspection for the board's bottom side.",
                "primary_group": "Solder Defects"
            }
        ]
    },
    {
        "id": "food-pharma",
        "name": FOOD,
        "description": "Food and pharmaceutical product labels, packaging and visible product checks.",
        "categories": [
            {"id": "label_inspection", "name": "Label Inspection", "description": "Verify printed information, labels and codes."},
            {"id": "packaging_inspection", "name": "Packaging Inspection", "description": "Verify packaging, product presence and visible defects."}
        ]
    }
]


def _inspection(
    inspection_id,
    name,
    description,
    domains,
    categories,
    engines,
    fields,
    hardware=None,
    status="Model Required",
    readiness_note="Configuration can be saved, but an inference pipeline and validated deployment assets are not available."
):
    return {
        "id": inspection_id,
        "name": name,
        "description": description,
        "supported_domains": domains,
        "supported_categories": categories,
        "supported_engines": engines,
        "configuration_schema": deepcopy(fields),
        "required_hardware": hardware or ["Industrial camera"],
        "implementation_status": status,
        "execution_ready": False,
        "readiness_note": readiness_note
    }


INSPECTIONS = [
    _inspection("automotive.ocr", "OCR", "Recognize serial numbers, part numbers and engraved or printed text.", [AUTOMOTIVE], ["general"], ["EasyOCR", "Tesseract"], OCR_FIELDS),
    _inspection("automotive.presence_absence", "Presence / Absence", "Check required components, counts and unexpected objects.", [AUTOMOTIVE], ["general"], ["YOLO"], DETECTION_FIELDS),
    _inspection("automotive.defect_detection", "Defect Detection", "Configure inspection for visible surface and manufacturing defects.", [AUTOMOTIVE], ["general"], ["YOLO", "OpenCV"], DEFECT_FIELDS),
    _inspection("automotive.measurements", "Measurements", "Configure 2D measurements. Physical units require valid calibration.", [AUTOMOTIVE], ["general"], ["OpenCV"], MEASUREMENT_FIELDS, status="Calibration Required", readiness_note="Physical dimensions require calibration; no measurement execution pipeline is available."),
]

PCB_TOP_METHODS = [
    (
        "presence_absence",
        "Presence / Absence",
        "Detect missing components, verify required classes and check expected component counts.",
        PCB_PRESENCE_FIELDS,
        ["YOLO"]
    ),
    (
        "polarity_check",
        "Polarity Check",
        "Verify diode and capacitor polarity and IC orientation.",
        PCB_POLARITY_FIELDS,
        ["YOLO", "OpenCV"]
    ),
    (
        "reversed_components",
        "Reversed Components",
        "Detect rotated, reversed or incorrectly oriented components.",
        PCB_REVERSED_FIELDS,
        ["YOLO", "OpenCV"]
    ),
    (
        "foreign_object_debris",
        "Foreign Object Debris (FOD)",
        "Detect unwanted objects, unnecessary materials and visible contamination.",
        FOD_FIELDS,
        ["YOLO", "OpenCV"]
    ),
    (
        "wrong_component_placement",
        "Wrong Component Placement",
        "Verify component type and placement against configured reference locations.",
        PCB_WRONG_PLACEMENT_FIELDS,
        ["YOLO", "OpenCV"]
    )
]

for method_id, name, description, fields, engines in PCB_TOP_METHODS:
    INSPECTIONS.append(_inspection(
        "pcb.top." + method_id,
        name,
        description,
        [PCB],
        ["top_side"],
        engines,
        fields,
        status="Model Required",
        readiness_note="Configuration can be saved. Validated PCB-specific model weights or image-comparison execution are required."
    ))

PCB_SOLDER_DEFECTS = [
    ("solder_bridge", "Solder Bridge", "Detect unintended solder connections between adjacent pads or leads."),
    ("pinhole", "Pinhole", "Detect pinholes in solder joints using a suitable trained inspection model."),
    ("excess_solder", "Excess Solder", "Detect excessive solder at component joints."),
    ("solder_balls", "Solder Balls", "Detect stray solder balls around solder joints."),
    ("solder_particles", "Solder Particles", "Detect loose solder particles on the board.")
]

for method_id, name, description in PCB_SOLDER_DEFECTS:
    INSPECTIONS.append(_inspection(
        "pcb.bottom." + method_id,
        name,
        description,
        [PCB],
        ["bottom_side"],
        ["YOLO", "OpenCV"],
        SOLDER_DEFECT_FIELDS,
        status="Model Required",
        readiness_note="A validated solder-defect model and an inference pipeline are required before execution."
    ))

FOOD_METHODS = [
    ("batch_number", "Batch number recognition", "OCR_FIELDS", "Recognize and validate batch or lot identifiers."),
    ("manufacturing_date", "Manufacturing date recognition", "DATE_FIELDS", "Recognize manufacturing dates and validate their format."),
    ("expiry_date", "Expiry date recognition", "DATE_FIELDS", "Recognize expiry dates and validate their format."),
    ("barcode", "Barcode verification", "BARCODE_FIELDS", "Configure barcode format and expected value checks."),
    ("qr_code", "QR code verification", "BARCODE_FIELDS", "Configure QR code format and expected value checks."),
    ("label_presence", "Label presence and absence", "DETECTION_FIELDS", "Configure label presence checks."),
    ("incorrect_label", "Incorrect label detection", "OCR_FIELDS", "Compare recognized label text with expected values."),
    ("missing_print", "Missing printed information", "OCR_FIELDS", "Configure required printed text checks."),
    ("cap_seal", "Cap and seal presence detection", "DETECTION_FIELDS", "Configure cap and seal presence checks."),
    ("packaging_defect", "Packaging defect detection", "DEFECT_FIELDS", "Configure visible packaging defect categories."),
    ("product_count", "Product counting", "DETECTION_FIELDS", "Configure expected product counts."),
    ("tablet_presence", "Tablet presence and absence", "DETECTION_FIELDS", "Configure visible tablet presence checks."),
    ("measurements", "Product dimension verification", "MEASUREMENT_FIELDS", "Configure 2D product dimension checks; physical units require calibration."),
]

for method_id, name, fields_name, description in FOOD_METHODS:
    field_schema = {
        "OCR_FIELDS": OCR_FIELDS,
        "DATE_FIELDS": DATE_FIELDS,
        "BARCODE_FIELDS": BARCODE_FIELDS,
        "DETECTION_FIELDS": DETECTION_FIELDS,
        "DEFECT_FIELDS": DEFECT_FIELDS,
        "MEASUREMENT_FIELDS": MEASUREMENT_FIELDS
    }[fields_name]
    categories = (
        ["label_inspection"]
        if method_id in {
            "batch_number", "manufacturing_date", "expiry_date", "barcode",
            "qr_code", "label_presence", "incorrect_label", "missing_print"
        }
        else ["packaging_inspection"]
    )
    engines = (
        ["EasyOCR", "Tesseract"] if fields_name in {"OCR_FIELDS", "DATE_FIELDS"}
        else ["Barcode decoder"] if fields_name == "BARCODE_FIELDS"
        else ["OpenCV"] if fields_name == "MEASUREMENT_FIELDS"
        else ["YOLO", "OpenCV"] if fields_name == "DEFECT_FIELDS"
        else ["YOLO"]
    )
    INSPECTIONS.append(_inspection(
        "food." + method_id,
        name,
        description,
        [FOOD],
        categories,
        engines,
        field_schema,
        status="Calibration Required" if fields_name == "MEASUREMENT_FIELDS" else "Model Required",
        readiness_note=(
            "Physical dimensions require calibration; no measurement execution pipeline is available."
            if fields_name == "MEASUREMENT_FIELDS"
            else "Configuration is available, but a validated model or execution pipeline is not available."
        )
    ))


def get_domains():
    return deepcopy(DOMAINS)


def get_domain(domain_name_or_id):
    return next(
        (
            domain for domain in DOMAINS
            if domain["id"] == domain_name_or_id
            or domain["name"] == domain_name_or_id
        ),
        None
    )


def get_inspections(domain_name_or_id, category=None):
    domain = get_domain(domain_name_or_id)
    if domain is None:
        return None

    return [
        deepcopy(inspection)
        for inspection in INSPECTIONS
        if domain["name"] in inspection["supported_domains"]
        and (category is None or category in inspection["supported_categories"])
    ]


def get_inspection(inspection_id):
    return next(
        (inspection for inspection in INSPECTIONS if inspection["id"] == inspection_id),
        None
    )


def validate_method_parameters(inspection, parameters):
    errors = []
    fields = inspection["configuration_schema"]
    fields_by_key = {field["key"]: field for field in fields}

    unknown_keys = set(parameters) - set(fields_by_key)
    if unknown_keys:
        errors.append("Unsupported parameter(s): " + ", ".join(sorted(unknown_keys)))

    for key, field in fields_by_key.items():
        value = parameters.get(key, field.get("default"))
        if field["required"] and (value is None or value == "" or value == []):
            errors.append(field["label"] + " is required.")
            continue
        if value is None or value == "":
            continue

        if field["type"] in {"number", "integer"}:
            is_invalid_number = (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or (field["type"] == "integer" and not isinstance(value, int))
            )
            if is_invalid_number:
                errors.append(
                    field["label"] + (
                        " must be an integer."
                        if field["type"] == "integer"
                        else " must be a number."
                    )
                )
                continue
            if field.get("minimum") is not None and value < field["minimum"]:
                errors.append(field["label"] + " must be at least " + str(field["minimum"]) + ".")
            if field.get("maximum") is not None and value > field["maximum"]:
                errors.append(field["label"] + " must be at most " + str(field["maximum"]) + ".")
        elif field["type"] == "boolean" and not isinstance(value, bool):
            errors.append(field["label"] + " must be true or false.")
        elif field["type"] in {"text", "select"} and not isinstance(value, str):
            errors.append(field["label"] + " must be text.")
        elif field["type"] == "multiselect":
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                errors.append(field["label"] + " must be a list of text values.")
            elif field.get("options") and not all(item in field["options"] for item in value):
                errors.append(field["label"] + " contains an unsupported selection.")

        if field["type"] == "select" and value not in field.get("options", []):
            errors.append(field["label"] + " contains an unsupported selection.")

    if parameters.get("regex"):
        try:
            re.compile(parameters["regex"])
        except (re.error, TypeError):
            errors.append("Regular expression is invalid.")

    if parameters.get("expected_value") and parameters.get("date_format"):
        try:
            datetime.strptime(
                parameters["expected_value"],
                parameters["date_format"]
            )
        except (TypeError, ValueError):
            errors.append("Expected date does not match the configured date format.")

    if inspection["id"].endswith(".ocr") or inspection["id"] in {
        "pcb.markings_ocr", "food.batch_number", "food.incorrect_label",
        "food.missing_print", "food.manufacturing_date", "food.expiry_date"
    }:
        if not any(parameters.get(key) for key in (
            "expected_text", "expected_serial_number", "expected_value", "regex"
        )):
            errors.append("Configure expected text, a serial number, an expected value, or a regular expression.")

    minimum_count = parameters.get("minimum_count")
    maximum_count = parameters.get("maximum_count")
    expected_count = parameters.get("expected_count")
    if (
        isinstance(minimum_count, (int, float))
        and not isinstance(minimum_count, bool)
        and isinstance(maximum_count, (int, float))
        and not isinstance(maximum_count, bool)
    ):
        if parameters["minimum_count"] > parameters["maximum_count"]:
            errors.append("Minimum object count cannot exceed maximum object count.")

    numeric_counts = all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in (expected_count, minimum_count, maximum_count)
        if value is not None
    )
    if numeric_counts and expected_count is not None and minimum_count is not None and expected_count < minimum_count:
        errors.append("Expected object count cannot be below the minimum count.")
    if numeric_counts and expected_count is not None and maximum_count is not None and expected_count > maximum_count:
        errors.append("Expected object count cannot exceed the maximum count.")

    roi_values = [
        parameters.get(key)
        for key in ("roi_x", "roi_y", "roi_width", "roi_height")
    ]
    if any(value is not None for value in roi_values):
        if any(value is None for value in roi_values):
            errors.append("ROI requires left, top, width, and height values.")
        elif (
            all(
                isinstance(value, (int, float)) and not isinstance(value, bool)
                for value in roi_values
            )
            and (parameters["roi_width"] <= 0 or parameters["roi_height"] <= 0)
        ):
            errors.append("ROI width and height must be greater than zero.")

    for json_key in ("camera_calibration", "expected_locations"):
        json_value = parameters.get(json_key)
        if json_value:
            try:
                parsed_value = json.loads(json_value)
                if not isinstance(parsed_value, (dict, list)):
                    errors.append(json_key.replace("_", " ").capitalize() + " must be a JSON object or array.")
            except (TypeError, json.JSONDecodeError):
                errors.append(json_key.replace("_", " ").capitalize() + " must contain valid JSON.")

    if parameters.get("unit") in {"mm", "cm"}:
        pixels_per_mm = parameters.get("pixels_per_mm")
        if not isinstance(pixels_per_mm, (int, float)) or pixels_per_mm <= 0:
            errors.append("A positive pixels-per-millimeter calibration is required for physical units.")

    return errors
