import math
import re


def _decision(passed, reasons, observed):
    return {
        "status": "PASS" if passed else "FAIL",
        "reasons": reasons,
        "observed": observed
    }


def _threshold(parameters, key):
    value = parameters.get(key, 0)
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):
        raise ValueError(key + " must be a number between 0 and 1.")
    return value


def _string_set(value, label):
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(label + " must be a list of text values.")
    return set(value)


def evaluate_ocr_result(recognized_text, confidence, parameters):
    if not isinstance(parameters, dict):
        raise ValueError("OCR parameters must be an object.")
    if not isinstance(recognized_text, str):
        raise ValueError("OCR result must provide recognized text.")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not math.isfinite(confidence)
        or not 0 <= confidence <= 1
    ):
        raise ValueError("OCR result must provide a confidence between 0 and 1.")

    text = recognized_text.strip()
    case_sensitive = parameters.get("case_sensitive", False)
    if not isinstance(case_sensitive, bool):
        raise ValueError("Case-sensitive comparison must be true or false.")
    compare = (lambda value: value) if case_sensitive else str.casefold
    reasons = []

    if confidence < _threshold(parameters, "min_confidence"):
        reasons.append("OCR confidence is below the configured threshold.")

    for key in ("expected_text", "expected_serial_number", "expected_value"):
        expected = parameters.get(key)
        if expected:
            if not isinstance(expected, str):
                raise ValueError(key + " must be text.")
            if compare(text) != compare(expected.strip()):
                reasons.append("Recognized text does not match " + key.replace("_", " ") + ".")

    pattern = parameters.get("regex")
    if pattern:
        if not isinstance(pattern, str):
            raise ValueError("Regular expression must be text.")
        try:
            matched = re.fullmatch(pattern, text)
        except re.error as error:
            raise ValueError("Regular expression is invalid.") from error
        if matched is None:
            reasons.append("Recognized text does not match the configured regular expression.")

    whitelist = parameters.get("character_whitelist")
    if whitelist:
        if not isinstance(whitelist, str):
            raise ValueError("Character whitelist must be text.")
        if any(character not in whitelist for character in text):
            reasons.append("Recognized text contains characters outside the whitelist.")

    blacklist = parameters.get("character_blacklist")
    if blacklist:
        if not isinstance(blacklist, str):
            raise ValueError("Character blacklist must be text.")
        if any(character in blacklist for character in text):
            reasons.append("Recognized text contains a blacklisted character.")

    return _decision(not reasons, reasons, {
        "text": recognized_text,
        "confidence": confidence
    })


def evaluate_presence_result(detections, parameters):
    if not isinstance(parameters, dict):
        raise ValueError("Detection parameters must be an object.")
    if not isinstance(detections, list):
        raise ValueError("Detection result must be a list from the configured detector.")

    threshold = _threshold(parameters, "confidence_threshold")
    for key in ("expected_count", "minimum_count", "maximum_count"):
        count = parameters.get(key)
        if count is not None and (
            isinstance(count, bool)
            or not isinstance(count, int)
            or count < 0
        ):
            raise ValueError(key + " must be a non-negative integer.")
    for key in ("detect_missing", "detect_unexpected"):
        if key in parameters and not isinstance(parameters[key], bool):
            raise ValueError(key + " must be true or false.")

    accepted = []
    reasons = []
    for detection in detections:
        if not isinstance(detection, dict):
            raise ValueError("Each detection must be an object.")
        class_name = detection.get("class_name")
        confidence = detection.get("confidence")
        if not isinstance(class_name, str) or not class_name:
            raise ValueError("Each detection must include a class name.")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise ValueError("Each detection must include a confidence between 0 and 1.")
        if confidence < threshold:
            reasons.append("A detected object is below the configured confidence threshold.")
        else:
            accepted.append(detection)

    required = _string_set(parameters.get("required_classes", []), "Required classes")
    optional = _string_set(parameters.get("optional_classes", []), "Optional classes")
    counts = {}
    for detection in accepted:
        class_name = detection["class_name"]
        counts[class_name] = counts.get(class_name, 0) + 1

    if parameters.get("detect_missing", True):
        for class_name in sorted(required - set(counts)):
            reasons.append("Required object is missing: " + class_name + ".")

    if parameters.get("detect_unexpected", True):
        allowed = required | optional
        for class_name in sorted(set(counts) - allowed):
            reasons.append("Unexpected object detected: " + class_name + ".")

    observed_count = len(accepted)
    expected_count = parameters.get("expected_count")
    minimum_count = parameters.get("minimum_count")
    maximum_count = parameters.get("maximum_count")
    if expected_count is not None and observed_count != expected_count:
        reasons.append("Object count does not match the expected count.")
    if minimum_count is not None and observed_count < minimum_count:
        reasons.append("Object count is below the configured minimum.")
    if maximum_count is not None and observed_count > maximum_count:
        reasons.append("Object count exceeds the configured maximum.")

    return _decision(not reasons, reasons, {
        "detections": accepted,
        "counts": counts,
        "total": observed_count
    })


def evaluate_defect_result(defects, parameters):
    if not isinstance(parameters, dict):
        raise ValueError("Defect parameters must be an object.")
    if not isinstance(defects, list):
        raise ValueError("Defect result must be a list from the configured detector.")

    selected_classes = _string_set(parameters.get("defect_classes", []), "Defect classes")
    threshold = _threshold(parameters, "confidence_threshold")
    minimum_area = parameters.get("minimum_defect_area", 0)
    if (
        isinstance(minimum_area, bool)
        or not isinstance(minimum_area, (int, float))
        or not math.isfinite(minimum_area)
        or minimum_area < 0
    ):
        raise ValueError("Minimum defect area must be a finite non-negative number.")
    accepted = []
    for defect in defects:
        if not isinstance(defect, dict):
            raise ValueError("Each defect must be an object.")
        class_name = defect.get("class_name")
        confidence = defect.get("confidence")
        area = defect.get("area")
        if not isinstance(class_name, str) or not class_name:
            raise ValueError("Each defect must include a class name.")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise ValueError("Each defect must include a confidence between 0 and 1.")
        if isinstance(area, bool) or not isinstance(area, (int, float)) or not math.isfinite(area):
            raise ValueError("Each defect must include a finite area in pixels.")
        if (
            confidence >= threshold
            and area >= minimum_area
            and (not selected_classes or class_name in selected_classes)
        ):
            accepted.append(defect)

    maximum = parameters.get("maximum_allowed_defects", 0)
    rule = parameters.get("acceptance_rule", "at_most_maximum")
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 0:
        raise ValueError("Maximum allowed defect count must be a non-negative integer.")
    if rule not in {"at_most_maximum", "zero_defects"}:
        raise ValueError("Acceptance rule is unsupported.")
    passed = len(accepted) <= maximum
    reasons = []
    if rule == "zero_defects" and accepted:
        passed = False
        reasons.append("Defects were detected and the configured rule requires zero defects.")
    elif len(accepted) > maximum:
        reasons.append("Detected defect count exceeds the configured maximum.")

    return _decision(passed, reasons, {
        "defects": accepted,
        "total": len(accepted)
    })


def evaluate_measurement_result(value, parameters):
    if not isinstance(parameters, dict):
        raise ValueError("Measurement parameters must be an object.")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Measurement result must be a finite numeric value.")

    unit = parameters.get("unit", "pixels")
    if unit not in ("pixels", "mm", "cm"):
        raise ValueError("Measurement unit is unsupported.")
    if unit in {"mm", "cm"}:
        pixels_per_mm = parameters.get("pixels_per_mm")
        if (
            isinstance(pixels_per_mm, bool)
            or not isinstance(pixels_per_mm, (int, float))
            or not math.isfinite(pixels_per_mm)
            or pixels_per_mm <= 0
        ):
            raise ValueError("Physical measurement requires valid pixels-per-millimeter calibration.")

    expected = parameters.get("expected_value")
    if isinstance(expected, bool) or not isinstance(expected, (int, float)) or not math.isfinite(expected):
        raise ValueError("Measurement configuration must include a finite expected value.")

    minimum_tolerance = parameters.get("minimum_tolerance", 0)
    maximum_tolerance = parameters.get("maximum_tolerance", 0)
    for key, tolerance in (
        ("minimum_tolerance", minimum_tolerance),
        ("maximum_tolerance", maximum_tolerance)
    ):
        if (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or tolerance < 0
        ):
            raise ValueError(key + " must be a finite non-negative number.")
    lower_bound = expected - minimum_tolerance
    upper_bound = expected + maximum_tolerance
    passed = lower_bound <= value <= upper_bound
    reasons = [] if passed else ["Measurement falls outside the configured tolerance."]
    return _decision(passed, reasons, {
        "value": value,
        "unit": unit,
        "lower_bound": lower_bound,
        "upper_bound": upper_bound
    })
