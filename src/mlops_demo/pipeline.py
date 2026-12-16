from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET = "target"
NUMERIC_FEATURES = ["age", "income", "tenure_months"]
CATEGORICAL_FEATURES = ["plan", "region"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_dataset(path: str | Path, *, require_target: bool = True) -> pd.DataFrame:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset does not exist: {path}")
    frame = pd.read_csv(path)
    if frame.columns.duplicated().any():
        raise ValueError("Dataset has duplicate column names")
    required = FEATURES + ([TARGET] if require_target else [])
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    if frame.empty:
        raise ValueError("Dataset is empty")
    if require_target and frame[TARGET].isna().any():
        raise ValueError("Target contains missing values")
    return frame


def make_model() -> Pipeline:
    numeric = Pipeline(
        [("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler())]
    )
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    preprocess = ColumnTransformer(
        [("numeric", numeric, NUMERIC_FEATURES), ("categorical", categorical, CATEGORICAL_FEATURES)]
    )
    return Pipeline(
        [
            ("preprocess", preprocess),
            ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )


def train_and_evaluate(frame: pd.DataFrame) -> tuple[Pipeline, dict[str, float]]:
    from sklearn.model_selection import train_test_split

    x, y = frame[FEATURES], frame[TARGET]
    if y.nunique() != 2:
        raise ValueError("This demo expects a binary target with exactly two classes")
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, random_state=42, stratify=y
    )
    model = make_model()
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    probabilities = model.predict_proba(x_test)[:, 1]
    metrics = {
        "accuracy": float(accuracy_score(y_test, predicted)),
        "f1": float(f1_score(y_test, predicted, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, probabilities)),
    }
    return model, metrics


def save_model(
    model: Pipeline, metrics: dict[str, float], output_dir: str | Path
) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    model_path = output / f"model-{timestamp}.joblib"
    manifest_path = output / f"metrics-{timestamp}.json"
    joblib.dump(model, model_path)
    manifest: dict[str, Any] = {
        "model": model_path.name,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "features": FEATURES,
        "target": TARGET,
        "metrics": metrics,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"model": str(model_path), "metrics": str(manifest_path)}


def make_drift_report(
    reference: pd.DataFrame, current: pd.DataFrame, output_path: str | Path
) -> str:
    from evidently.metric_preset import DataDriftPreset
    from evidently.report import Report

    for label, frame in (("reference", reference), ("current", current)):
        missing = sorted(set(FEATURES) - set(frame.columns))
        if missing:
            raise ValueError(f"{label} dataset is missing features: {missing}")
        if frame.empty:
            raise ValueError(f"{label} dataset is empty")
    report = Report(metrics=[DataDriftPreset()])
    report.run(reference_data=reference[FEATURES], current_data=current[FEATURES])
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report.save_html(str(path))
    return str(path)
