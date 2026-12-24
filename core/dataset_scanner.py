from __future__ import annotations

from pathlib import Path
from PIL import Image
from .yolo_validator import validate_yolo_annotation

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def read_class_names(data_yaml=None, classes_file=None):
    """Read class names from a YOLO YAML file, or a one-name-per-line classes.txt."""
    if data_yaml:
        try:
            import yaml
            obj = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8")) or {}
            names = obj.get("names")
            if isinstance(names, dict):
                return [str(names[k]) for k in sorted(names, key=lambda x: int(x))]
            if isinstance(names, list):
                return [str(name) for name in names]
        except (OSError, ValueError, TypeError, ImportError):
            pass
    if classes_file:
        try:
            path = Path(classes_file)
            names = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()]
            if path.is_file() and names and any(names):
                return names
        except (OSError, UnicodeError):
            pass
    return None


def scan_dataset(image_dir, label_dir, class_names=None, progress=None):
    images_root, labels_root = Path(image_dir), Path(label_dir)
    images = sorted(p for p in images_root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)
    labels = sorted(p for p in labels_root.rglob("*.txt") if p.is_file() and p.name.lower() != "classes.txt")
    image_by_key = {p.relative_to(images_root).with_suffix("").as_posix(): p for p in images}
    label_by_key = {p.relative_to(labels_root).with_suffix("").as_posix(): p for p in labels}
    image_stem = {}
    label_stem = {}
    for key, path in image_by_key.items(): image_stem.setdefault(path.stem, []).append((key, path))
    for key, path in label_by_key.items(): label_stem.setdefault(path.stem, []).append((key, path))
    # Flat independent folders match by filename stem; relative paths take precedence.
    match = {}
    for ikey, ipath in image_by_key.items():
        if ikey in label_by_key:
            match[ikey] = label_by_key[ikey]
        elif len(image_stem[ipath.stem]) == 1 and len(label_stem.get(ipath.stem, [])) == 1:
            match[ikey] = label_stem[ipath.stem][0][1]
    used_labels = set(match.values())
    results, corrupt, missing_labels = [], [], []
    total = len(images)
    for idx, img in enumerate(images, 1):
        key = img.relative_to(images_root).with_suffix("").as_posix()
        label = match.get(key)
        try:
            with Image.open(img) as im:
                im.verify()
            with Image.open(img) as im:
                size = im.size
        except Exception as exc:
            corrupt.append({"image_filename": str(img), "details": str(exc)})
            size = None
        if label is None:
            missing_labels.append(str(img))
            validation = {"image_filename": img.name, "label_filename": "", "empty": False,
                          "valid": False, "annotations": [], "issues": []}
        else:
            validation = validate_yolo_annotation(label, class_names, size, img.name)
        results.append({"image": str(img), "label": str(label) if label else None,
                        "size": size, "validation": validation})
        if progress: progress(idx, total, str(img))
    missing_images = [str(p) for p in labels if p not in used_labels]
    issues = [issue for row in results for issue in row["validation"]["issues"]]
    class_counts = {}
    valid_annotations = 0
    invalid_line_keys = set()
    for row in results:
        bad_lines = {issue["line_number"] for issue in row["validation"]["issues"] if issue["line_number"] is not None}
        invalid_line_keys.update((row["validation"]["label_filename"], line) for line in bad_lines)
        for ann in row["validation"]["annotations"]:
            class_counts[ann["class_id"]] = class_counts.get(ann["class_id"], 0) + 1
            if ann["line_number"] in bad_lines:
                invalid_line_keys.add((row["validation"]["label_filename"], ann["line_number"]))
            else:
                valid_annotations += 1
    return {"image_dir": str(images_root), "label_dir": str(labels_root), "images": results,
            "class_names": list(class_names) if class_names is not None else None,
            "total_images": len(images), "total_labels": len(labels),
            "valid_annotations": valid_annotations,
            "invalid_annotations": len(invalid_line_keys),
            "total_items": len(images) + len(missing_images),
            "invalid_items": sum(
                row["label"] is None or row["size"] is None or bool(row["validation"]["issues"])
                for row in results
            ) + len(missing_images),
            "invalid_files": sum(bool(x["label"]) and not x["validation"]["valid"] for x in results),
            "issues": issues, "total_issues": len(issues), "class_distribution": class_counts,
            "missing_labels": missing_labels, "missing_images": missing_images,
            "corrupted_images": corrupt,
            "empty_labels": [x["label"] for x in results if x["label"] and x["validation"]["empty"]]}
