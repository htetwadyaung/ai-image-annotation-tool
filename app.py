"""Command line and compatibility entry points for dataset services."""
from pathlib import Path
from core.dataset_cleaner import clean_dataset as _clean_dataset
from core.yolo_validator import check_yolo_annotation, validate_yolo_annotation
from core.dataset_scanner import scan_dataset
from core.report_generator import export_report


def clean_dataset(labels_dir, output_dir):
    """Preserve the original function name while writing only to a separate output."""
    return _clean_dataset(labels_dir, output_dir)


if __name__ == "__main__":
    from main_dashboard import Dashboard
    Dashboard().mainloop()
