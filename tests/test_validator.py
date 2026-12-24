from core.yolo_validator import validate_yolo_annotation


def test_validation_detects_common_issues(tmp_path):
    p = tmp_path / "sample.txt"
    p.write_text("0 .5 .5 .2 .2\n-1 .5 .5 .2 .2\n2 .5 .5 .2 .2\n0 .5 .5 .2 .2\n0 nope .5 .1 .1\n0 .5 .5 .0 .2\n0 .95 .5 .2 .2\n", encoding="utf-8")
    result = validate_yolo_annotation(p, ["object"])
    kinds = {issue["issue_type"] for issue in result["issues"]}
    assert result["valid"] is False
    assert {"negative_class_id", "unknown_class_id", "duplicate_annotation", "non_numeric", "invalid_box_size", "box_outside_image"} <= kinds


def test_empty_label_is_separate_and_not_invalid(tmp_path):
    p = tmp_path / "negative.txt"
    p.write_text("\n", encoding="utf-8")
    result = validate_yolo_annotation(p)
    assert result["empty"] is True
    assert result["valid"] is True
    assert result["issues"][0]["issue_type"] == "empty_label"


def test_column_count_and_non_integer_class(tmp_path):
    p = tmp_path / "bad.txt"
    p.write_text("0 0.5 0.5\n1.5 .5 .5 .2 .2\n", encoding="utf-8")
    kinds = [i["issue_type"] for i in validate_yolo_annotation(p)["issues"]]
    assert "column_count" in kinds
    assert "non_integer_class_id" in kinds
