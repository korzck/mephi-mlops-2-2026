import tempfile
import unittest
from pathlib import Path

import pandas as pd

from mlops_demo.pipeline import FEATURES, TARGET, load_dataset, save_model, train_and_evaluate


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.frame = pd.DataFrame(
            {
                "age": [21, 28, 35, 44, 52, 61, 23, 31, 48, 57, 67, 39],
                "income": [
                    30000,
                    38000,
                    42000,
                    51000,
                    58000,
                    65000,
                    32000,
                    40000,
                    53000,
                    61000,
                    71000,
                    47000,
                ],
                "tenure_months": [2, 7, 15, 24, 31, 42, 4, 10, 28, 39, 50, 20],
                "plan": ["basic", "basic", "plus", "plus", "premium", "premium"] * 2,
                "region": ["north", "south", "west"] * 4,
                "target": [0, 0, 0, 1, 1, 1] * 2,
            }
        )

    def test_load_rejects_missing_feature(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            self.frame.drop(columns=[FEATURES[0]]).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "missing required columns"):
                load_dataset(path)

    def test_training_returns_finite_metrics_and_saves_artifacts(self) -> None:
        model, metrics = train_and_evaluate(self.frame)
        self.assertEqual(set(metrics), {"accuracy", "f1", "roc_auc"})
        self.assertTrue(all(0 <= value <= 1 for value in metrics.values()))
        with tempfile.TemporaryDirectory() as directory:
            paths = save_model(model, metrics, directory)
            self.assertTrue(Path(paths["model"]).is_file())
            self.assertTrue(Path(paths["metrics"]).is_file())

    def test_training_rejects_non_binary_target(self) -> None:
        frame = self.frame.copy()
        frame[TARGET] = 1
        with self.assertRaisesRegex(ValueError, "binary target"):
            train_and_evaluate(frame)


if __name__ == "__main__":
    unittest.main()
