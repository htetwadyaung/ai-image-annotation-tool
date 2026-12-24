from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class AnnotationIssue:
    image_filename: str | None
    label_filename: str
    line_number: int | None
    issue_type: str
    original_annotation: str
    details: str
    suggested_action: str

    def as_dict(self):
        return asdict(self)


def validate_yolo_annotation(file_path, class_names: Iterable[str] | None = None,
                             image_size: tuple[int, int] | None = None,
                             image_filename: str | None = None):
    """Validate YOLO detection labels without changing the source file."""
    path = Path(file_path)
    issues: list[AnnotationIssue] = []
    boxes = []
    if not path.is_file():
        return {"label_filename": path.name, "image_filename": image_filename,
                "empty": False, "valid": False, "annotations": boxes,
                "issues": [AnnotationIssue(image_filename, path.name, None, "missing_label", "",
                                            "Label file does not exist.", "Create or locate the matching label file.").as_dict()]}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        return {"label_filename": path.name, "image_filename": image_filename,
                "empty": False, "valid": False, "annotations": boxes,
                "issues": [AnnotationIssue(image_filename, path.name, None, "unreadable_label", "",
                                            str(exc), "Check file encoding and permissions.").as_dict()]}
    nonblank = [(n, s.strip()) for n, s in enumerate(lines, 1) if s.strip()]
    empty = not nonblank
    if empty:
        issues.append(AnnotationIssue(image_filename, path.name, None, "empty_label", "",
                                      "Label file is empty; this may be a valid negative image.",
                                      "Review whether the image contains no target objects."))
    seen = {}
    names = list(class_names) if class_names is not None else None
    for line_no, raw in nonblank:
        fields = raw.split()
        if len(fields) != 5:
            issues.append(AnnotationIssue(image_filename, path.name, line_no, "column_count", raw,
                                          f"Expected 5 values, found {len(fields)}.", "Review the line manually."))
            continue
        try:
            class_number = float(fields[0])
        except ValueError as exc:
            issues.append(AnnotationIssue(image_filename, path.name, line_no, "non_numeric", raw,
                                          str(exc), "Review the numeric values manually."))
            continue
        if not __import__('math').isfinite(class_number):
            issues.append(AnnotationIssue(image_filename, path.name, line_no, "non_numeric", raw,
                                          "Class ID must be a finite number.", "Review the numeric values manually."))
            continue
        if not class_number.is_integer():
            issues.append(AnnotationIssue(image_filename, path.name, line_no, "non_integer_class_id", raw,
                                          "Class ID must be an integer.", "Use a configured integer class ID."))
            continue
        class_id = int(class_number)
        try:
            coords = [float(v) for v in fields[1:]]
            if not all(__import__('math').isfinite(v) for v in coords):
                raise ValueError("values must be finite numbers")
        except ValueError as exc:
            issues.append(AnnotationIssue(image_filename, path.name, line_no, "non_numeric", raw,
                                          str(exc), "Review the numeric values manually."))
            continue
        line_issues = []
        if class_id < 0:
            line_issues.append(("negative_class_id", "Class ID cannot be negative.", "Use a configured non-negative class ID."))
        if names is not None and (class_id < 0 or class_id >= len(names)):
            line_issues.append(("unknown_class_id", f"Class ID {class_id} is not in the configured class list.", "Check data.yaml or the class ID."))
        xc, yc, width, height = coords
        if any(value < 0 or value > 1 for value in coords):
            line_issues.append(("coordinate_range", "Coordinates and dimensions must be within [0, 1].", "Review normalized YOLO values."))
        if width <= 0 or height <= 0:
            line_issues.append(("invalid_box_size", "Width and height must be greater than zero.", "Review the box dimensions."))
        if xc - width / 2 < 0 or yc - height / 2 < 0 or xc + width / 2 > 1 or yc + height / 2 > 1:
            line_issues.append(("box_outside_image", "Bounding box extends beyond normalized image boundaries.", "Review box center and dimensions."))
        normalized = " ".join(fields)
        if normalized in seen:
            line_issues.append(("duplicate_annotation", f"Duplicates line {seen[normalized]}.", "Confirm whether the duplicate should be removed."))
        else:
            seen[normalized] = line_no
        for kind, details, action in line_issues:
            issues.append(AnnotationIssue(image_filename, path.name, line_no, kind, raw, details, action))
        boxes.append({"class_id": class_id, "x_center": xc, "y_center": yc,
                      "width": width, "height": height, "line_number": line_no, "raw": raw})
    return {"label_filename": path.name, "image_filename": image_filename,
            "empty": empty, "valid": not any(i.issue_type != "empty_label" for i in issues),
            "annotations": boxes, "issues": [i.as_dict() for i in issues]}


def check_yolo_annotation(file_path):
    """Compatibility wrapper for the original public API."""
    result = validate_yolo_annotation(file_path)
    errors = [f"Line {i['line_number']}: {i['details']}" if i["line_number"] else i["details"]
              for i in result["issues"] if i["issue_type"] != "empty_label"]
    valid_lines = []
    path = Path(file_path)
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines(keepends=True):
            if line.strip():
                # Keep only lines that passed validation, conservatively matching raw lines.
                if not any(i["original_annotation"] == line.strip() for i in result["issues"]):
                    valid_lines.append(line)
    return bool(errors), errors, valid_lines
