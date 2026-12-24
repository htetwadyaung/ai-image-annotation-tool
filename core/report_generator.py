from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def export_report(report, path, fmt=None, cleaning_summary=None):
    path = Path(path)
    fmt = (fmt or path.suffix.lstrip(".")).lower()
    payload = {"dataset_path": report.get("image_dir", ""),
               "label_path": report.get("label_dir", ""),
               "scan_date": datetime.now(timezone.utc).isoformat(),
               "total_images": report.get("total_images", 0),
               "total_annotation_files": report.get("total_labels", 0),
               "valid_annotations": report.get("valid_annotations", 0),
               "invalid_annotations": report.get("invalid_annotations", 0),
               "invalid_files": report.get("invalid_files", 0),
               "total_issues": report.get("total_issues", 0),
               "issue_categories": {}, "class_distribution": report.get("class_distribution", {}),
               "missing_images": report.get("missing_images", []),
               "missing_labels": report.get("missing_labels", []),
               "corrupted_images": report.get("corrupted_images", []),
               "empty_labels": report.get("empty_labels", []),
               "issues": report.get("issues", []), "cleaning_summary": cleaning_summary}
    for issue in payload["issues"]:
        key = issue["issue_type"]
        payload["issue_categories"][key] = payload["issue_categories"].get(key, 0) + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    elif fmt == "txt":
        lines = [f"{key}: {value}" for key, value in payload.items() if key != "issues"]
        lines += ["", "Issues:"] + [f"- {i['image_filename']} line {i['line_number']}: {i['issue_type']} — {i['details']}" for i in payload["issues"]]
        path.write_text("\n".join(lines), encoding="utf-8")
    elif fmt == "csv":
        fields = ["record_type", "field", "value", "image_filename", "label_filename", "line_number", "issue_type", "original_annotation", "details", "suggested_action"]
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for key, value in payload.items():
                if key != "issues": writer.writerow({"record_type": "summary", "field": key, "value": json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value})
            for issue in payload["issues"]: writer.writerow({"record_type": "issue", **issue})
    else:
        raise ValueError("Report format must be CSV, JSON, or TXT.")
    return path
