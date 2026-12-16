from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator


def train_model() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    data_path = Path(os.environ.get("ML_DATA_PATH", root / "data/raw/train.csv")).resolve()
    if not data_path.is_file():
        raise FileNotFoundError(data_path)
    output = Path(os.environ.get("ML_ARTIFACT_DIR", root / "artifacts")).resolve()
    output.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix="retrain-", dir=output))
    subprocess.run(
        [
            "docker", "run", "--rm",
            "--platform", os.environ.get("ML_IMAGE_PLATFORM", "linux/amd64"),
            "--user", f"{os.getuid()}:{os.getgid()}",
            "--mount", f"type=bind,source={data_path},target=/input/train.csv,readonly",
            "--mount", f"type=bind,source={run_dir},target=/output",
            os.environ["ML_API_BASE_IMAGE"],
            "python", "/app/retrain.py", "--data", "/input/train.csv",
            "--output-dir", "/output",
            "--min-roc-auc", os.environ.get("ML_MIN_ROC_AUC", "0.60"),
        ],
        check=True,
    )
    manifest = next(run_dir.glob("metrics-*.json"))
    model = run_dir / json.loads(manifest.read_text())["model"]
    return {"model": str(model), "metrics": str(manifest)}


def promote_model(artifacts: dict[str, str]) -> None:
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        ["bash", "scripts/promote_model.sh", artifacts["model"], artifacts["metrics"]],
        cwd=root,
        check=True,
    )


with DAG(
    dag_id="mlops_retrain_model",
    description=(
        "Validate training data, retrain a classifier, evaluate and persist versioned outputs"
    ),
    start_date=datetime(2024, 1, 1),
    schedule=timedelta(days=7),
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    catchup=False,
    max_active_runs=1,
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
    promote = PythonOperator(
        task_id="promote_model",
        python_callable=promote_model,
        op_kwargs={"artifacts": retrain.output},
        retries=0,
    )
    drift >> retrain >> promote
