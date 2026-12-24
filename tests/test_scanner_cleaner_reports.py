import json
from PIL import Image
from core.dataset_scanner import read_class_names, scan_dataset
from core.dataset_cleaner import clean_dataset, split_dataset_by_issues
from core.report_generator import export_report


def make_dataset(tmp_path):
    images, labels = tmp_path / "images", tmp_path / "labels"
    images.mkdir(); labels.mkdir()
    Image.new("RGB", (100, 60), "white").save(images / "a.jpg")
    (images / "broken.jpg").write_bytes(b"not an image")
    (labels / "a.txt").write_text("0 .5 .5 .4 .4\n0 2 .5 .1 .1\n", encoding="utf-8")
    (labels / "missing.txt").write_text("", encoding="utf-8")
    return images, labels


def test_scanner_matches_and_detects_missing_and_corrupt(tmp_path):
    images, labels = make_dataset(tmp_path)
    result = scan_dataset(images, labels)
    assert result["total_images"] == 2
    assert len(result["missing_labels"]) == 1
    assert len(result["missing_images"]) == 1
    assert len(result["corrupted_images"]) == 1
    assert result["total_issues"] >= 2


def test_cleaner_keeps_source_unchanged_and_defaults_to_report_only_changes(tmp_path):
    images, labels = make_dataset(tmp_path)
    source = labels / "a.txt"
    original = source.read_text(encoding="utf-8")
    output = tmp_path / "cleaned"
    result = clean_dataset(labels, output)
    assert source.read_text(encoding="utf-8") == original
    assert (output / "a.txt").read_text(encoding="utf-8") == original
    assert result["corrupted"] == 1


def test_cleaner_selected_categories_and_report_formats(tmp_path):
    images, labels = make_dataset(tmp_path)
    output = tmp_path / "cleaned"
    clean_dataset(labels, output, {"coordinate_range"})
    assert (output / "a.txt").read_text(encoding="utf-8").strip() == "0 .5 .5 .4 .4"
    result = scan_dataset(images, labels)
    for fmt in ("json", "csv", "txt"):
        path = export_report(result, tmp_path / f"report.{fmt}")
        assert path.is_file() and path.stat().st_size > 0
    assert json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))["total_images"] == 2


def test_cleaner_refuses_output_inside_source(tmp_path):
    images, labels = make_dataset(tmp_path)
    try:
        clean_dataset(labels, labels / "nested")
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe output path was accepted")


def test_split_dataset_separates_valid_and_problem_files_without_changing_sources(tmp_path):
    images, labels = make_dataset(tmp_path)
    Image.new("RGB", (120, 80), "white").save(images / "good.png")
    (labels / "good.txt").write_text("0 .5 .5 .2 .2\n", encoding="utf-8")
    original_bad = (labels / "a.txt").read_bytes()
    output = tmp_path / "separated"

    summary = split_dataset_by_issues(images, labels, output)

    assert summary["valid_images"] == 1
    assert summary["valid_labels"] == 1
    assert summary["review_images"] == 2
    assert summary["review_labels"] == 2
    assert (output / "valid" / "images" / "good.png").is_file()
    assert (output / "valid" / "labels" / "good.txt").read_text(encoding="utf-8") == "0 .5 .5 .2 .2\n"
    assert (output / "issues" / "labels" / "a.txt").read_bytes() == original_bad
    assert (output / "issues" / "images" / "broken.jpg").is_file()
    assert (labels / "a.txt").read_bytes() == original_bad


def test_split_dataset_refuses_nonempty_output_folder(tmp_path):
    images, labels = make_dataset(tmp_path)
    output = tmp_path / "existing"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")

    try:
        split_dataset_by_issues(images, labels, output)
    except FileExistsError:
        pass
    else:
        raise AssertionError("non-empty output folder was accepted")


def test_classes_txt_names_are_used_for_validation_and_preview_data(tmp_path):
    images, labels = tmp_path / "images", tmp_path / "labels"
    images.mkdir(); labels.mkdir()
    Image.new("RGB", (80, 60), "white").save(images / "car.jpg")
    (labels / "car.txt").write_text("1 .5 .5 .2 .2\n", encoding="utf-8")
    (labels / "classes.txt").write_text("person\ncar\n", encoding="utf-8")

    names = read_class_names(classes_file=labels / "classes.txt")
    result = scan_dataset(images, labels, class_names=names)

    assert names == ["person", "car"]
    assert result["class_names"] == ["person", "car"]
    assert result["images"][0]["validation"]["valid"] is True
    assert result["images"][0]["validation"]["annotations"][0]["class_id"] == 1
    assert result["total_labels"] == 1


def test_dataset_quality_counts_empty_missing_and_bad_pairs_once(tmp_path):
    images, labels = tmp_path / "images", tmp_path / "labels"
    images.mkdir(); labels.mkdir()
    for name in ("good", "empty", "missing", "bad"):
        Image.new("RGB", (80, 60), "white").save(images / f"{name}.jpg")
    (labels / "good.txt").write_text("0 .5 .5 .2 .2\n", encoding="utf-8")
    (labels / "empty.txt").write_text("", encoding="utf-8")
    (labels / "bad.txt").write_text("0 1.2 .5 .8 .8\n", encoding="utf-8")
    (labels / "orphan.txt").write_text("0 .5 .5 .2 .2\n", encoding="utf-8")

    result = scan_dataset(images, labels)

    assert result["total_items"] == 5
    assert result["invalid_items"] == 4
    assert result["total_items"] - result["invalid_items"] == 1
