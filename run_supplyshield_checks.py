"""Run the reproducible SupplyShield offline demo pipeline.

The core workflow uses synthetic demonstration data and does not require MySQL.
Database-backed analytics are separate and require a configured local MySQL instance.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PIPELINE = [
    ("Generate synthetic training data", "generate_synthetic_data.py"),
    ("Validate synthetic training data", "validate_synthetic_data.py"),
    ("Train baseline delivery model", "train_delivery_model.py"),
    ("Evaluate model against a baseline", "evaluate_model.py"),
    ("Compare model alternatives", "improve_delivery_model.py"),
    ("Save final model and metadata", "save_final_model.py"),
    ("Validate model (time-aware CV, baselines, leakage)", "validate_delivery_model.py"),
    ("Generate illustrative batch predictions", "batch_delivery_predictions.py"),
    ("Validate batch predictions", "validate_batch_predictions.py"),
    ("Test prediction interface", "test_delivery_model.py"),
]

OPTIONAL_CHECKS = [
    ("Prediction and optional MySQL integration", "integration_check.py"),
]


def run_script(label: str, script: str, optional: bool = False) -> bool:
    print(f"\n{'=' * 72}\n{label}\n{'=' * 72}", flush=True)
    path = ROOT / script
    if not path.exists():
        print(f"FAIL | Missing script: {script}", flush=True)
        return optional
    result = subprocess.run(
        [sys.executable, str(path)],
        cwd=ROOT,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        print(f"PASS | {label}", flush=True)
        return True
    if optional:
        print(f"SKIP/WARNING | {label}; configure MySQL if needed.", flush=True)
        return True
    print(f"FAIL | {label} (exit code {result.returncode})", flush=True)
    return False


def main() -> int:
    print("SUPPLYSHIELD — REPRODUCIBLE PROJECT CHECKS", flush=True)
    results = []
    for label, script in PIPELINE:
        results.append((label, run_script(label, script)))

    for label, script in OPTIONAL_CHECKS:
        results.append((label, run_script(label, script, optional=True)))

    print(f"\n{'=' * 72}\nFINAL SUMMARY\n{'=' * 72}", flush=True)
    for label, passed in results:
        print(f"{'PASS' if passed else 'FAIL'} | {label}", flush=True)

    required_failed = [
        label for label, passed in results[:len(PIPELINE)] if not passed
    ]
    passed_count = len(PIPELINE) - len(required_failed)
    print(f"\nRequired offline pipeline: {passed_count}/{len(PIPELINE)} passed")
    if required_failed:
        print("Resolve required pipeline failures before publishing.")
        return 1

    print("Offline demo pipeline completed.")
    print("MySQL integration is optional and must be verified on your machine.")
    print("Synthetic model metrics are not evidence of real-world accuracy.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
