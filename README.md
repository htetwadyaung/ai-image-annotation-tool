# AI Image Annotation Review & Dataset Preparation Tool

A local Windows desktop application for reviewing YOLO detection annotations, checking image and label coverage, and exporting valid and problem files into separate folders. The interface uses CustomTkinter and Pillow. Dataset scanning and clean export run in background threads so the window remains responsive.

## Features

### Dashboard

- Shows total images, total annotation rows, valid dataset items, issue count, and class count after a scan.
- Displays overall dataset validity as valid items divided by all scanned items.
- Shows scan progress and whether validation is waiting, running, complete, or failed.
- Uses a light blue and white theme with Lucide icons.
- Resizes the main content into a 70/30 left and right column layout.

### Dataset selection and scanning

- Select an image folder and a matching label folder independently.
- Supports a dataset containing `images/` and `labels/` folders. If the selected folder does not contain both, the application asks for the label folder.
- Scans image files recursively. Supported formats are JPG, JPEG, PNG, BMP, WEBP, TIF, and TIFF.
- Matches images and labels by relative path first, then by filename stem when each stem is unique.
- Detects missing labels, labels without matching images, corrupted images, and empty label files.
- Reads class names from `data.yaml`. If that configuration does not provide names, it can read one class name per line from `classes.txt` in the label or image folder, or one level above either folder.
- Excludes `classes.txt` from YOLO label-file counts.

### YOLO annotation validation

Validates detection labels in the format:

```text
class_id x_center y_center width height
```

The validator checks column count, numeric values, integer and non-negative class IDs, configured class ranges, normalized coordinates, positive box dimensions, image boundaries, and duplicate annotations. Issues include the affected image or label, line number where available, issue type, details, and suggested action.

Empty label files are reported as issues. For the dashboard's dataset-quality score, an empty label, a missing label, a corrupted image, or an image with invalid annotations makes that dataset item invalid.

### Image preview

- Shows the current image and its YOLO bounding boxes.
- Displays class names on the boxes. Class IDs remain available in the image information panel.
- Includes previous and next image controls, zoom in and out, and fit-to-window.
- Drag the image to pan after zooming. Hold Ctrl and use the mouse wheel to zoom.
- Shows image filename, dimensions, box count, and classes.
- Selecting **View** for an issue opens its associated image and highlights the relevant annotation line when available.

### Annotation Issues

- Lists up to three issues per page with severity and a **View** action.
- Uses previous and next icon buttons to navigate pages.
- Shows the image filename as text. It does not show image thumbnails in the table.

### Validation results and counts

- **Total Images** counts scanned image files.
- **Total Annotations** counts valid and invalid annotation rows.
- **Valid Items** and **Invalid Items** count image and label dataset entries. An image with multiple issues is counted as one invalid item. Label files without a matching image are counted as additional invalid items.
- **Issues Found** counts individual issue records. It can be larger than Invalid Items when one item has multiple issues.
- The validation ring shows `valid items / total items`. For example, five invalid items among 500 images produce 495 valid items and 99% dataset validity.

### Clean Dataset export

1. Run validation.
2. Click **Clean Dataset**.
3. Select an empty output folder outside the original image and label folders.
4. Confirm the export.

The application creates this structure:

```text
output/
├── valid/
│   ├── images/
│   └── labels/
└── issues/
    ├── images/
    └── labels/
```

Valid image and label pairs go under `valid/`. Items with missing or empty labels, corrupted images, or annotation issues go under `issues/`. Labels without a matching image are copied under `issues/labels/`. Source files are read and copied without modification. After a successful export, the dashboard clears the loaded dataset state.

### Report export helper

CSV, JSON, and TXT report generation is available through the Python report helper in `core/report_generator.py`. The **Generate Report** button is currently absent from the dashboard.

Example:

```python
from core.dataset_scanner import read_class_names, scan_dataset
from core.report_generator import export_report

names = read_class_names(
    "dataset/data.yaml",
    classes_file="dataset/labels/classes.txt",
)
result = scan_dataset(
    "dataset/images",
    "dataset/labels",
    class_names=names,
)
export_report(result, "output/validation_report.json")
```

Choose a `.csv`, `.json`, or `.txt` output extension to select the report format.

### Python compatibility helpers

`app.py` keeps the small compatibility API for existing scripts:

- `check_yolo_annotation(file_path)` returns whether the label has errors, error messages, and lines that pass validation.
- `validate_yolo_annotation(file_path, class_names=None, image_size=None, image_filename=None)` returns detailed YOLO validation data.
- `scan_dataset(image_dir, label_dir, class_names=None)` scans a dataset and returns image, annotation, issue, and dataset-quality results.
- `clean_dataset(labels_dir, output_dir)` creates a separate label copy using the original cleaner behavior.
- `export_report(report, path, fmt=None, cleaning_summary=None)` writes a CSV, JSON, or TXT report.

The GUI's **Clean Dataset** action uses `split_dataset_by_issues(...)` from `core/dataset_cleaner.py` to export image and label files into `valid/` and `issues/` folders.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Packages listed in `requirements.txt`

## Install and run on Windows

### 1. Clone the repository

```bash
git clone https://github.com/htetwadyaung/ai-image-annotation-tool.git
cd ai-image-annotation-tool
```

### 2. Create and activate a virtual environment

Open PowerShell in the project folder and run:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

### 3. Install dependencies and run the application

```powershell
python -m pip install -r requirements.txt
python app.py
```

## Project structure

```text
AI-Image-Annotation-Tool/
├── app.py
├── main_dashboard.py
├── requirements.txt
├── README.md
├── core/
│   ├── dataset_scanner.py
│   ├── yolo_validator.py
│   ├── dataset_cleaner.py
│   └── report_generator.py
├── assets/
│   └── icons/
├── tests/
├── test_dataset_image/        Optional local test images
├── test_dataset_txt/          Optional local YOLO labels
└── best.pt                    Existing model, not loaded by the app
```

## Run tests

```powershell
pytest -v
```

The tests cover YOLO validation, image and label scanning, missing and corrupted files, safe dataset export, class-name loading, and CSV, JSON, and TXT reports. Tests use temporary datasets.

## Project files

```text
app.py                         Application and compatibility entry point
main_dashboard.py              CustomTkinter dashboard
core/dataset_scanner.py        Recursive scan, matching, class names, dataset statistics
core/yolo_validator.py         YOLO detection annotation validation
core/dataset_cleaner.py        Safe label cleaning and valid/issues dataset export
core/report_generator.py       CSV, JSON, and TXT report generation
assets/icons/                  Lucide SVG and PNG assets
tests/                         Automated tests
best.pt                        Existing model file, preserved and unused
```

## Current limitations

- Report generation is implemented in Python but does not currently have a dashboard button.
- The clean export copies images and label files. It does not copy `data.yaml` or `classes.txt` into the output folders.
- Dataset validity treats empty labels as invalid for this application's dataset-quality score. This is appropriate when every image is expected to have annotation content. For a dataset that intentionally uses negative images, review those empty-label issues before treating them as annotation errors.

## Technologies used

- Python
- CustomTkinter
- Pillow (PIL)
- YOLO detection annotation format
- YAML class configuration
- Python threading
- Pytest
- Lucide icons

## Project purpose

This project brings YOLO dataset scanning, annotation validation, image visualization, issue review, and safe dataset export together in one local desktop application.
