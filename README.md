# AI Image Annotation Review & Dataset Preparation Tool

A Windows desktop application for reviewing YOLO detection datasets. It scans image and label folders, validates annotation files, previews bounding boxes, lists dataset issues, and can copy files into separate valid and issue folders. The application is built with Python and CustomTkinter.

## Application Screenshot

![Application UI](images/app-ui.png)

### Dashboard and dataset selection

- Select an image folder and its matching YOLO label folder independently.
- Scan images recursively in common formats: JPG, JPEG, PNG, BMP, WEBP, TIF, and TIFF.
- Match image and label files using relative paths, with unique filename stems as a fallback.
- Show image, annotation, valid item, issue, and class totals after validation.
- Run scanning in a background thread and show progress in the dashboard.

The dashboard is a single page with an image preview and annotation issue table on the left, and validation and dataset information panels on the right.

### Class names

Class names can be read from YOLO `data.yaml` or from a `classes.txt` file with one class name per line. The scanner checks the selected dataset folder and nearby image and label folders for these files. `classes.txt` is not counted as a YOLO annotation file.

### YOLO annotation validation

The validator checks detection labels in this format:

```text
class_id x_center y_center width height
```

It reports malformed column counts, non-numeric values, negative or non-integer class IDs, unknown configured classes, out-of-range normalized values, invalid box sizes, boxes outside image boundaries, and duplicate annotations. Each issue includes available file, line, detail, and suggested action information.

Empty label files are reported as `empty_label` issues. They may represent intentional negative images, so review them according to the dataset's labeling rules.

### Image preview and issue review

- Preview the selected image with YOLO bounding boxes and class names.
- Navigate images with Previous and Next controls.
- Zoom in, zoom out, or fit the image to the preview.
- Drag to pan after zooming; Ctrl + mouse wheel also changes zoom.
- View image dimensions, file name, box count, and detected class information.
- Use an issue's **View** action to navigate to its related image and highlight the relevant annotation when possible.
- The Annotation Issues table shows three issues per page and provides icon controls to move between pages. It displays image filenames as text, without thumbnails.

### Understanding dashboard counts

- **Total Images** is the number of supported image files found.
- **Total Annotations** is the number of valid and invalid YOLO annotation rows. Empty or missing label files do not add annotation rows.
- **Valid Items** and **Invalid Items** count dataset entries, rather than individual issue records. An image with one or more problems counts as one invalid item; an unmatched label file is an additional invalid item.
- **Issues Found** counts individual issue records and can be larger than the number of invalid items.
- The validation percentage is based on valid items divided by all dataset items. An empty or missing label can therefore make the dataset percentage less than 100% even when there are no invalid annotation rows.

### Clean Dataset

After validation, select **Clean Dataset**, choose a separate empty output folder, and confirm the export. The app copies source files into this structure:

```text
output/
├── valid/
│   ├── images/
│   └── labels/
└── issues/
    ├── images/
    └── labels/
```

Image and label files associated with issues, including missing or empty labels and corrupted images, go into the `issues` folders. Unmatched label files are copied to `issues/labels/`. The operation does not modify source files. The chosen output must be outside the source folders and empty. After a successful export, the dashboard clears its loaded dataset state.

### Report generation

CSV, JSON, and TXT report export is available through `core/report_generator.py`. The current dashboard does not include a Generate Report button.

Example:

```python
from core.dataset_scanner import read_class_names, scan_dataset
from core.report_generator import export_report

class_names = read_class_names(
    "dataset/data.yaml",
    classes_file="dataset/labels/classes.txt",
)
result = scan_dataset(
    "dataset/images",
    "dataset/labels",
    class_names=class_names,
)
export_report(result, "output/validation_report.json")
```

Use a `.csv`, `.json`, or `.txt` file extension to select the output format.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Dependencies listed in `requirements.txt`

## Install and run

Open PowerShell in the project folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

If PowerShell blocks virtual environment activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

`app.py` is the application entry point and starts the dashboard.

## Project structure

```text
ai-image-annotation-tool/
├── app.py
├── main_dashboard.py
├── requirements.txt
├── README.md
├── annotation_tool.log       Runtime log file
├── assets/
│   └── icons/                 Lucide SVG and PNG icon assets
├── core/
│   ├── dataset_scanner.py
│   ├── yolo_validator.py
│   ├── dataset_cleaner.py
│   └── report_generator.py
└── tests/
    ├── test_validator.py
    └── test_scanner_cleaner_reports.py
```

## Python API

`app.py` exposes compatibility helpers for scripts:

```python
from app import (
    check_yolo_annotation,
    clean_dataset,
    export_report,
    scan_dataset,
    validate_yolo_annotation,
)
```

- `check_yolo_annotation(file_path)` returns whether errors were found, error messages, and valid source lines.
- `validate_yolo_annotation(file_path, class_names=None, image_size=None, image_filename=None)` returns annotation and issue details.
- `scan_dataset(image_dir, label_dir, class_names=None)` scans and summarizes an image and label dataset.
- `clean_dataset(labels_dir, output_dir)` writes a separate label copy and returns a cleaning summary.
- `export_report(report, path, fmt=None, cleaning_summary=None)` exports CSV, JSON, or TXT data.

The GUI's **Clean Dataset** action uses `split_dataset_by_issues(...)` from `core/dataset_cleaner.py` to copy image and label files into valid and issue folders.

## Tests

Run the test suite from the project folder:

```powershell
pytest -v
```

The tests use temporary datasets to check annotation validation, image and label matching, missing and corrupted files, safe cleaning, class-name loading, and CSV, JSON, and TXT report output.

## Current limitations

- Report generation is implemented as a Python helper but is not available from the dashboard UI.
- The clean dataset export copies images and labels; it does not copy `data.yaml` or `classes.txt` into the output folders.
- Empty labels are included in the issue set and make their associated image an invalid dataset item. Review these cases if the dataset intentionally contains negative images.
- The current project folder does not include a `best.pt` model file, and the application does not run model inference.

## Technologies

- Python
- CustomTkinter
- Pillow
- PyYAML
- YOLO detection label format
- Python threading and queues
- Pytest
- Lucide icon assets
