import importlib.util
import os
import shutil
import subprocess

from app.services.inspection_registry import INSPECTIONS


ENGINE_DEFINITIONS = [
    {
        "id": "easyocr",
        "name": "EasyOCR",
        "category": "OCR",
        "dependencies": ["easyocr", "torch"],
        "supported_formats": [],
        "processing_devices": ["cpu", "cuda"],
        "model_task": "ocr"
    },
    {
        "id": "tesseract",
        "name": "Tesseract",
        "category": "OCR",
        "dependencies": ["pytesseract"],
        "native_executable": "tesseract",
        "supported_formats": [],
        "processing_devices": ["cpu"],
        "model_task": "ocr"
    },
    {
        "id": "yolo",
        "name": "YOLO",
        "category": "Detection / Segmentation",
        "dependencies": ["ultralytics", "torch"],
        "supported_formats": [".pt"],
        "processing_devices": ["cpu", "cuda"],
        "model_tasks": ["detection", "segmentation"]
    },
    {
        "id": "opencv",
        "name": "OpenCV",
        "category": "Computer Vision",
        "dependencies": ["cv2"],
        "supported_formats": [],
        "processing_devices": ["cpu"],
        "model_tasks": ["measurement", "reference_comparison", "preprocessing"]
    },
    {
        "id": "barcode_decoder",
        "name": "Barcode decoder",
        "category": "Barcode / QR",
        "dependencies": ["pyzbar", "zxingcpp"],
        "dependency_mode": "any",
        "supported_formats": [],
        "processing_devices": ["cpu"],
        "model_task": "barcode"
    }
]


def _dependency_available(module_name):
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError, ModuleNotFoundError):
        return False


def _tesseract_languages(executable):
    if not executable:
        return []
    try:
        result = subprocess.run(
            [executable, "--list-langs"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return [
        line.strip()
        for line in result.stdout.splitlines()[1:]
        if line.strip()
    ]


def _engine_readiness(definition, gpu_available):
    dependencies = definition["dependencies"]
    dependency_states = {
        name: _dependency_available(name)
        for name in dependencies
    }
    if definition.get("native_executable"):
        dependency_states[definition["native_executable"]] = bool(
            shutil.which(definition["native_executable"])
        )

    dependencies_available = (
        any(dependency_states.values())
        if definition.get("dependency_mode") == "any"
        else all(dependency_states.values())
    )
    status = "Engine Ready" if dependencies_available else "Dependency Required"
    note = (
        "Dependencies are available; a compatible registered model and validation are still required."
        if dependencies_available
        else "Install the required engine dependencies before execution."
    )

    if definition["id"] == "opencv" and dependencies_available:
        status = "Configuration Available"
        note = "OpenCV is installed; model execution and result validation are not registered."

    if definition["id"] == "tesseract":
        executable = shutil.which("tesseract")
        languages = _tesseract_languages(executable)
        if dependencies_available and not languages:
            status = "Dependency Required"
            note = "Tesseract is installed but no OCR language resources could be verified."
        else:
            dependency_states["tesseract_languages"] = bool(languages)

    devices = ["cpu"] if os.cpu_count() else []
    if gpu_available and "cuda" in definition["processing_devices"]:
        devices.append("cuda")

    return {
        "dependencies": dependency_states,
        "dependencies_available": dependencies_available,
        "processing_devices": devices,
        "status": status,
        "execution_ready": False,
        "detail": note
    }


def get_engine_registry(domain=None, category=None, method_ids=None):
    candidate_methods = [
        item for item in INSPECTIONS
        if (domain is None or domain in item["supported_domains"])
        and (category is None or category in item["supported_categories"])
        and (method_ids is None or item["id"] in method_ids)
    ]
    gpu_available = bool(shutil.which("nvidia-smi"))
    engines = []

    for definition in ENGINE_DEFINITIONS:
        compatible_methods = [
            {
                "id": method["id"],
                "name": method["name"],
                "domains": method["supported_domains"],
                "categories": method["supported_categories"]
            }
            for method in candidate_methods
            if definition["name"] in method["supported_engines"]
        ]
        if not compatible_methods:
            continue
        engines.append({
            **definition,
            "compatible_methods": compatible_methods,
            **_engine_readiness(definition, gpu_available)
        })

    return {
        "engines": engines,
        "devices": {
            "cpu_available": bool(os.cpu_count()),
            "cpu_count": os.cpu_count() or 0,
            "cuda_available": gpu_available
        }
    }


def get_inspection_methods(domain, category=None):
    return [
        {
            "id": method["id"],
            "name": method["name"],
            "supported_domains": method["supported_domains"],
            "supported_categories": method["supported_categories"],
            "supported_engines": method["supported_engines"],
            "implementation_status": method["implementation_status"],
            "execution_ready": method["execution_ready"],
            "readiness_note": method["readiness_note"]
        }
        for method in INSPECTIONS
        if domain in method["supported_domains"]
        and (category is None or category in method["supported_categories"])
    ]
