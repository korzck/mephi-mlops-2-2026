from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator


def train_model() -> dict[str, str]:
    from mlops_demo.pipeline import load_dataset, save_model, train_and_evaluate

    root = Path(__file__).resolve().parents[1]
    data_path = os.environ.get("ML_DATA_PATH", str(root / "data/raw/train.csv"))
    output_dir = os.environ.get("ML_ARTIFACT_DIR", str(root / "artifacts"))
    minimum_auc = float(os.environ.get("ML_MIN_ROC_AUC", "0.60"))
    data = load_dataset(data_path)
    model, metrics = train_and_evaluate(data)
    if metrics["roc_auc"] < minimum_auc:
        raise ValueError(f"ROC AUC {metrics['roc_auc']:.3f} is below required {minimum_auc:.3f}")
    return save_model(model, metrics, output_dir)


with DAG(
    dag_id="mlops_retrain_model",
    description=(
        "Validate training data, retrain a classifier, evaluate and persist versioned outputs"
    ),
    start_date=datetime(2024, 1, 1),
    schedule=timedelta(days=7),
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    catchup=False,
    tags=["mlops", "retraining"],
) as dag:
    drift = BashOperator(
        task_id="check_data_drift",
        cwd=str(Path(__file__).resolve().parents[1]),
        bash_command='"$DRIFT_PYTHON" scripts/check_drift.py',
        env={"DRIFT_PYTHON": os.environ.get("ML_DRIFT_PYTHON", "python3")},
        append_env=True,
    )
    retrain = PythonOperator(task_id="retrain_and_validate", python_callable=train_model)
    drift >> retrain
