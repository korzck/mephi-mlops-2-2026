import argparse

from mlops_demo.pipeline import load_dataset, save_model, train_and_evaluate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="data/raw/train.csv")
    parser.add_argument("--output-dir", default="artifacts")
    parser.add_argument("--min-roc-auc", type=float, default=0.60)
    args = parser.parse_args()
    frame = load_dataset(args.data)
    model, metrics = train_and_evaluate(frame)
    print("Holdout metrics:", metrics)
    if metrics["roc_auc"] < args.min_roc_auc:
        raise SystemExit(f"ROC AUC {metrics['roc_auc']:.3f} is below {args.min_roc_auc:.3f}")
    print("Saved:", save_model(model, metrics, args.output_dir))


if __name__ == "__main__":
    main()
