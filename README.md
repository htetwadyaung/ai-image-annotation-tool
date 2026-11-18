# AI Image Annotation Review & Dataset Preparation Tool

A specialized utility designed to streamline the dataset curation pipeline for computer vision models. This tool helps in identifying, reviewing, and correcting annotation inconsistencies from platforms like Roboflow and Label Studio, ensuring a high-quality, clean dataset for model training.

## Key Features
- **Annotation Review**: Automatically parses and flags inconsistent or erroneous labels in YOLO format.
- **Dataset Consistency**: Corrects class mismatches and bounding box anomalies.
- **Training Preparation**: Exports clean, verified datasets ready for training pipelines.

## Project Structure
- `app.py`: Core logic for parsing, filtering, and correcting annotation files.
- `gui.py`: A modern user-friendly desktop interface to upload and inspect dataset metrics easily.

![Annotation Tool UI](images/annotation_ui.png)
