from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)


RANDOM_STATE = 42
TEST_SIZE = 0.25
TARGET_COLUMN = "defect_type"


def load_steel_plates_data(csv_path):
    """Load and validate the external steel plates dataset."""
    path = Path(csv_path)

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(path)

    if TARGET_COLUMN not in df.columns:
        raise ValueError(f"Missing target column: {TARGET_COLUMN}")

    if df.empty:
        raise ValueError("Dataset is empty.")

    if df[TARGET_COLUMN].isna().any():
        raise ValueError("Target column contains missing values.")

    X = df.drop(columns=[TARGET_COLUMN])
    y = df[TARGET_COLUMN].astype(str)

    if X.empty or X.shape[1] == 0:
        raise ValueError("No input features found.")

    if not all(pd.api.types.is_numeric_dtype(dtype) for dtype in X.dtypes):
        raise ValueError("All input features must be numeric.")

    if X.isna().any().any():
        raise ValueError("Input features contain missing values.")

    if not np.isfinite(X.to_numpy(dtype=float)).all():
        raise ValueError("Input features contain non-finite values.")

    if y.nunique() < 2:
        raise ValueError("At least two target classes are required.")

    if (y.value_counts() < 2).any():
        raise ValueError(
            "Every target class needs at least two observations "
            "for stratified splitting."
        )

    return X, y


def evaluate_defect_classifier(
    csv_path,
    test_size=TEST_SIZE,
    random_state=RANDOM_STATE,
):
    """Evaluate DefectDNA classification against a majority baseline."""
    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1.")

    X, y = load_steel_plates_data(csv_path)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    baseline = DummyClassifier(strategy="most_frequent")
    baseline.fit(X_train, y_train)
    baseline_predictions = baseline.predict(X_test)

    model = RandomForestClassifier(
        n_estimators=400,
        class_weight="balanced_subsample",
        min_samples_leaf=2,
        random_state=random_state,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    labels = sorted(y.unique().tolist())

    baseline_metrics = {
        "accuracy": float(
            accuracy_score(y_test, baseline_predictions)
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_test, baseline_predictions)
        ),
        "macro_f1": float(
            f1_score(
                y_test,
                baseline_predictions,
                average="macro",
                zero_division=0,
            )
        ),
    }

    model_metrics = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_test, predictions)
        ),
        "macro_f1": float(
            f1_score(
                y_test,
                predictions,
                average="macro",
                zero_division=0,
            )
        ),
        "weighted_f1": float(
            f1_score(
                y_test,
                predictions,
                average="weighted",
                zero_division=0,
            )
        ),
    }

    report = classification_report(
        y_test,
        predictions,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )

    return {
        "dataset": "UCI Steel Plates Faults",
        "observations": int(len(X)),
        "feature_count": int(X.shape[1]),
        "class_count": int(y.nunique()),
        "train_observations": int(len(X_train)),
        "test_observations": int(len(X_test)),
        "random_state": int(random_state),
        "test_size": float(test_size),
        "baseline": baseline_metrics,
        "model": model_metrics,
        "per_class": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "f1_score": float(report[label]["f1-score"]),
                "support": int(report[label]["support"]),
            }
            for label in labels
        },
        "confusion_matrix": confusion_matrix(
            y_test,
            predictions,
            labels=labels,
        ).tolist(),
        "class_labels": labels,
        "feature_importance": {
            name: float(value)
            for name, value in sorted(
                zip(X.columns, model.feature_importances_),
                key=lambda item: item[1],
                reverse=True,
            )
        },
        "limitations": [
            "Historical defect-classification dataset.",
            "Random holdout evaluation, not temporal validation.",
            "Results do not establish live factory performance.",
            "No production intervention records are available.",
        ],
    }
