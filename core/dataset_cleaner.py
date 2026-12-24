from __future__ import annotations

import shutil
from pathlib import Path
from .dataset_scanner import scan_dataset
from .yolo_validator import validate_yolo_annotation


def clean_dataset(labels_dir, output_dir, selected_issue_categories=None, report_only=False):
    """Copy labels to a separate tree, omitting selected invalid lines only."""
    source, target = Path(labels_dir).resolve(), Path(output_dir).resolve()
    if source == target or source in target.parents:
        raise ValueError("Output must be a separate folder outside the source labels folder.")
    if target == source or target in source.parents:
        raise ValueError("Output folder cannot be an ancestor of the source labels folder.")
    selected = set(selected_issue_categories or [])
    summary = {"total": 0, "clean": 0, "corrupted": 0, "written": 0,
               "report_only": report_only, "details": {}, "manual_review": []}
    files = sorted(p for p in source.rglob("*.txt") if p.name.lower() != "classes.txt")
    for file in files:
        summary["total"] += 1
        validation = validate_yolo_annotation(file)
        issues = [i for i in validation["issues"] if i["issue_type"] != "empty_label"]
        if not issues:
            summary["clean"] += 1
            keep_lines = file.read_text(encoding="utf-8-sig").splitlines(keepends=True)
        else:
            summary["corrupted"] += 1
            summary["details"][str(file.relative_to(source))] = issues
            # By default, preserve every source line and only report issues.
            # Removal happens only when the user explicitly selects categories.
            invalid_lines = {i["line_number"] for i in issues if i["line_number"] and
                             selected and i["issue_type"] in selected}
            summary["manual_review"].append(str(file.relative_to(source)))
            keep_lines = [line for idx, line in enumerate(file.read_text(encoding="utf-8-sig").splitlines(keepends=True), 1)
                          if idx not in invalid_lines]
        if not report_only:
            destination = target / file.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text("".join(keep_lines), encoding="utf-8")
            summary["written"] += 1
    return summary


def split_dataset_by_issues(image_dir, labels_dir, output_dir, class_names=None):
    """Copy image/label pairs into separate valid and review folders without editing sources."""
    images_root = Path(image_dir).resolve()
    labels_root = Path(labels_dir).resolve()
    target = Path(output_dir).resolve()
    if not images_root.is_dir() or not labels_root.is_dir():
        raise ValueError("Both the image and label folders must exist.")
    for source in (images_root, labels_root):
        if target == source or source in target.parents or target in source.parents:
            raise ValueError("Output must be separate from and outside both source folders.")
    if target.exists() and any(target.iterdir()):
        raise FileExistsError("Choose an empty output folder so existing files are not overwritten.")
    for group in ("valid", "issues"):
        (target / group / "images").mkdir(parents=True, exist_ok=True)
        (target / group / "labels").mkdir(parents=True, exist_ok=True)

    scan = scan_dataset(images_root, labels_root, class_names=class_names)
    summary = {
        "valid_images": 0,
        "review_images": 0,
        "valid_labels": 0,
        "review_labels": 0,
        "orphan_labels": 0,
        "copied_images": 0,
        "copied_labels": 0,
        "issue_count": scan["total_issues"] + len(scan["missing_labels"]) + len(scan["missing_images"]) + len(scan["corrupted_images"]),
        "output_dir": str(target),
    }
    used_labels = set()

    def copy_file(source, destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    for row in scan["images"]:
        image_source = Path(row["image"])
        label_source = Path(row["label"]) if row["label"] else None
        has_issues = (
            label_source is None
            or row["size"] is None
            or bool(row["validation"]["issues"])
        )
        group = "issues" if has_issues else "valid"
        image_relative = image_source.relative_to(images_root)
        copy_file(image_source, target / group / "images" / image_relative)
        summary["copied_images"] += 1
        summary["review_images" if has_issues else "valid_images"] += 1
        if label_source is not None:
            used_labels.add(label_source.resolve())
            label_relative = label_source.relative_to(labels_root)
            copy_file(label_source, target / group / "labels" / label_relative)
            summary["copied_labels"] += 1
            summary["review_labels" if has_issues else "valid_labels"] += 1

    for label_source in sorted(labels_root.rglob("*.txt")):
        if label_source.name.lower() == "classes.txt" or label_source.resolve() in used_labels:
            continue
        relative = label_source.relative_to(labels_root)
        copy_file(label_source, target / "issues" / "labels" / relative)
        summary["review_labels"] += 1
        summary["orphan_labels"] += 1
        summary["copied_labels"] += 1

    return summary
