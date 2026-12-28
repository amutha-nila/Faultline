import pandas as pd
import pytest

from faultline.analytics.defect_model import (
    load_steel_plates_data,
    evaluate_defect_classifier,
)


DATASET = "data/external/steel_plates_faults.csv"


def test_load_steel_plates_dataset():
    X, y = load_steel_plates_data(DATASET)

    assert X.shape == (1941, 27)
    assert y.nunique() == 7
    assert X.isna().sum().sum() == 0


def test_target_is_not_in_input_features():
    X, y = load_steel_plates_data(DATASET)

    assert "defect_type" not in X.columns
    assert y.name == "defect_type"


def test_loader_rejects_missing_target(tmp_path):
    path = tmp_path / "invalid.csv"
    pd.DataFrame({"feature": [1, 2, 3]}).to_csv(
        path, index=False
    )

    with pytest.raises(ValueError, match="Missing target"):
        load_steel_plates_data(path)


def test_loader_rejects_missing_feature_values(tmp_path):
    path = tmp_path / "invalid.csv"
    pd.DataFrame({
        "feature": [1, None, 3],
        "defect_type": ["A", "B", "A"],
    }).to_csv(path, index=False)

    with pytest.raises(ValueError, match="missing"):
        load_steel_plates_data(path)


def test_evaluation_rejects_invalid_test_size():
    with pytest.raises(ValueError, match="test_size"):
        evaluate_defect_classifier(DATASET, test_size=1.0)


def test_classifier_beats_majority_baseline():
    result = evaluate_defect_classifier(DATASET)

    assert result["observations"] == 1941
    assert result["feature_count"] == 27
    assert result["class_count"] == 7

    assert result["model"]["accuracy"] > result["baseline"]["accuracy"]
    assert result["model"]["macro_f1"] > result["baseline"]["macro_f1"]

    assert len(result["confusion_matrix"]) == 7
    assert sum(map(sum, result["confusion_matrix"])) == 486


def test_per_class_metrics_are_valid():
    result = evaluate_defect_classifier(DATASET)

    assert len(result["per_class"]) == 7

    for metrics in result["per_class"].values():
        assert 0 <= metrics["precision"] <= 1
        assert 0 <= metrics["recall"] <= 1
        assert 0 <= metrics["f1_score"] <= 1
        assert metrics["support"] > 0
