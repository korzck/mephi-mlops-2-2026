from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    output = Path("data/raw")
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    def sample(size: int, shifted: bool = False) -> pd.DataFrame:
        age = rng.normal(42 + (8 if shifted else 0), 12, size).clip(18, 85)
        income = rng.lognormal(10.7 + (0.25 if shifted else 0), 0.45, size)
        tenure = rng.gamma(3, 12, size).clip(0, 180)
        plan = rng.choice(
            ["basic", "plus", "premium"],
            size,
            p=[0.5, 0.35, 0.15] if not shifted else [0.2, 0.4, 0.4],
        )
        region = rng.choice(["north", "south", "west"], size)
        logit = -1.3 + 0.05 * (age - 40) + 0.015 * (tenure - 24) + (plan == "premium") * 1.0
        probability = 1 / (1 + np.exp(-logit))
        target = rng.binomial(1, probability)
        return pd.DataFrame(
            {
                "age": age,
                "income": income,
                "tenure_months": tenure,
                "plan": plan,
                "region": region,
                "target": target,
            }
        )

    sample(1200).to_csv(output / "train.csv", index=False)
    sample(600).to_csv(output / "reference.csv", index=False)
    sample(600, shifted=True).to_csv(output / "current.csv", index=False)
    print(f"Generated train/reference/current CSV files in {output}")


if __name__ == "__main__":
    main()
