import argparse

from mlops_demo.pipeline import load_dataset, make_drift_report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", default="data/raw/reference.csv")
    parser.add_argument("--current", default="data/raw/current.csv")
    parser.add_argument("--output", default="reports/drift.html")
    args = parser.parse_args()
    reference = load_dataset(args.reference, require_target=False)
    current = load_dataset(args.current, require_target=False)
    print("Saved drift report:", make_drift_report(reference, current, args.output))


if __name__ == "__main__":
    main()
