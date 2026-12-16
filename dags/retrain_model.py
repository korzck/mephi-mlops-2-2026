from __future__ import annotations

import os
from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator


def train_model() -> dict[str, str]:
    from mlops_demo.pipeline import load_dataset, save_model, train_and_evaluate

    data_path = os.environ.get("ML_DATA_PATH", "data/raw/train.csv")
    output_dir = os.environ.get("ML_ARTIFACT_DIR", "artifacts")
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
    schedule=None,
    catchup=False,
    tags=["mlops", "retraining"],
) as dag:
    PythonOperator(task_id="retrain_and_validate", python_callable=train_model)
