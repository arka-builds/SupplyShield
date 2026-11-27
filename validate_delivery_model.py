"""Rigorous validation of the delivery-delay model (Roadmap phase 4).

Adds what the single random 80/20 split cannot show:

  1. Time-aware validation  - train on earlier orders, test on later ones, plus
     expanding-window cross-validation (no future data leaks into training).
  2. Meaningful baselines   - majority class and a per-supplier historical late-rate.
  3. Feature-leakage review - every feature must be known when the order is placed;
     identifier/target-like columns are flagged; permutation importance shows what
     the model relies on.
  4. Calibration            - Brier score and reliability bins for the probabilities.
  5. A data-readiness gate  - refuses to call results "reliable" on tiny samples.

Usage:
    python validate_delivery_model.py                      # synthetic demo data
    python validate_delivery_model.py --data supplyshield_ml_dataset.csv
        (dataset produced by prepare_ml_dataset.py from MySQL; rows without an
         actual delivery outcome are ignored)

Writes model_validation_report.json and merges a short `validation` summary into
supplyshield_model_metadata.json so the web app's ML page can display it.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parent
REPORT_FILE = ROOT / "model_validation_report.json"
METADATA_FILE = ROOT / "supplyshield_model_metadata.json"
TARGET = "was_late"
CATEGORICAL = ["supplier_id", "supplier_region", "supplier_category", "product_id", "product_category"]
NUMERIC = ["quantity", "unit_cost", "planned_lead_days"]
FEATURES = CATEGORICAL + NUMERIC
# Columns that exist in the data but must never be model inputs.
FORBIDDEN = ["actual_delivery_date", "delivery_variance_days", "order_status", "was_late", "order_id", "order_date", "expected_delivery_date"]
MIN_RELIABLE_ROWS = 300       # below this, estimates are too noisy to trust
MIN_PER_CLASS = 30


def build_model() -> Pipeline:
    pre = ColumnTransformer([
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ("numeric", "passthrough", NUMERIC),
    ])
    clf = RandomForestClassifier(n_estimators=200, max_depth=4, min_samples_leaf=10,
                                 max_features="sqrt", class_weight="balanced", random_state=42)
    return Pipeline([("preprocessing", pre), ("classifier", clf)])


def safe_auc(y, p):
    return float(roc_auc_score(y, p)) if len(set(y)) == 2 else float("nan")


def metrics(y, prob, threshold=0.5):
    pred = (prob >= threshold).astype(int)
    return {"accuracy": float(accuracy_score(y, pred)), "f1_late": float(f1_score(y, pred, zero_division=0)),
            "roc_auc": safe_auc(y, prob), "brier": float(brier_score_loss(y, prob))}


class SupplierPrior:
    """Baseline: predict each supplier's historical late-rate from training rows."""
    def fit(self, X, y):
        self.rates = y.groupby(X["supplier_id"]).mean()
        self.default = float(y.mean())
        return self

    def predict_proba(self, X):
        return X["supplier_id"].map(self.rates).fillna(self.default).to_numpy(dtype=float)


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df[df[TARGET].notna()].copy()           # drop undelivered orders (no outcome yet)
    df[TARGET] = df[TARGET].astype(int)
    df["order_date"] = pd.to_datetime(df["order_date"])
    return df.sort_values(["order_date", "order_id"]).reset_index(drop=True)


def leakage_review(df: pd.DataFrame) -> list[dict]:
    findings = []
    leaked = [c for c in FEATURES if c in FORBIDDEN]
    findings.append({"check": "No post-order information used as a feature", "passed": not leaked,
                     "detail": "Features: " + ", ".join(FEATURES) if not leaked else f"Leaky: {leaked}"})
    lead_ok = ((pd.to_datetime(df["expected_delivery_date"]) - df["order_date"]).dt.days == df["planned_lead_days"]).all()
    findings.append({"check": "planned_lead_days derives only from order & expected dates", "passed": bool(lead_ok),
                     "detail": "Known at order time; not the actual delivery date."})
    # A single feature that nearly separates the target would indicate leakage.
    worst = ("", 0.0)
    for col in FEATURES:
        if col in NUMERIC:
            auc = safe_auc(df[TARGET], df[col])
            score = abs(auc - 0.5) + 0.5 if not np.isnan(auc) else 0.5
        else:
            rate = df.groupby(col)[TARGET].transform("mean")
            auc = safe_auc(df[TARGET], rate)
            score = auc if not np.isnan(auc) else 0.5
        if score > worst[1]:
            worst = (col, score)
    findings.append({"check": "No single feature almost perfectly predicts the outcome (AUC < 0.90)", "passed": worst[1] < 0.90,
                     "detail": f"Strongest single feature: {worst[0]} (AUC {worst[1]:.3f})"})
    ids = df["supplier_id"].nunique(), df["product_id"].nunique()
    findings.append({"check": "Identifier-like features have few levels (no memorisable IDs)", "passed": max(ids) <= 50,
                     "detail": f"{ids[0]} suppliers, {ids[1]} products. Supplier/product IDs are entity attributes, but a new supplier is unseen by the model."})
    return findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(ROOT / "synthetic_ml_training_data.csv"))
    args = ap.parse_args(argv)
    path = Path(args.data)
    if not path.exists():
        print(f"FAIL | Dataset not found: {path}. Run generate_synthetic_data.py first.")
        return 1
    df = load(path)
    synthetic = "data_source" in df and (df["data_source"] == "SYNTHETIC").all()
    n = len(df)
    per_class = df[TARGET].value_counts().to_dict()
    print("=" * 70 + "\nSUPPLYSHIELD — DELIVERY MODEL VALIDATION\n" + "=" * 70)
    print(f"Dataset: {path.name} | rows with outcome: {n} | late/on-time: {per_class.get(1, 0)}/{per_class.get(0, 0)} | synthetic: {synthetic}")

    ready = n >= MIN_RELIABLE_ROWS and min(per_class.get(0, 0), per_class.get(1, 0)) >= MIN_PER_CLASS
    if n < 40 or len(per_class) < 2:
        print("FAIL | Not enough labelled rows with both outcomes to validate (need at least 40).")
        return 1

    X, y = df[FEATURES], df[TARGET]

    # 1a. Chronological hold-out: oldest 80% train, newest 20% test.
    cut = int(n * 0.8)
    Xtr, Xte, ytr, yte = X.iloc[:cut], X.iloc[cut:], y.iloc[:cut], y.iloc[cut:]
    model = build_model().fit(Xtr, ytr)
    p_time = model.predict_proba(Xte)[:, 1]
    time_holdout = metrics(yte, p_time)
    train_acc = float(accuracy_score(ytr, model.predict(Xtr)))
    time_holdout["train_accuracy"] = train_acc
    time_holdout["train_test_gap"] = train_acc - time_holdout["accuracy"]

    # 1b. Expanding-window CV (5 folds, always train on the past, test on the next block).
    folds = []
    edges = np.linspace(int(n * 0.4), n, 6).astype(int)
    for a, b in zip(edges[:-1], edges[1:]):
        if len(set(y.iloc[:a])) < 2 or len(set(y.iloc[a:b])) < 2:
            continue
        m = build_model().fit(X.iloc[:a], y.iloc[:a])
        folds.append(metrics(y.iloc[a:b], m.predict_proba(X.iloc[a:b])[:, 1]))
    cv_auc = [f["roc_auc"] for f in folds]
    cv_acc = [f["accuracy"] for f in folds]

    # 1c. Shuffled stratified CV for comparison with the time-aware numbers.
    skf = StratifiedKFold(5, shuffle=True, random_state=42)
    shuf_auc = []
    for tr, te in skf.split(X, y):
        m = build_model().fit(X.iloc[tr], y.iloc[tr])
        shuf_auc.append(safe_auc(y.iloc[te], m.predict_proba(X.iloc[te])[:, 1]))

    # 2. Baselines on the same chronological hold-out.
    majority = DummyClassifier(strategy="prior").fit(Xtr, ytr)
    base_major = metrics(yte, majority.predict_proba(Xte)[:, 1])
    base_major["accuracy"] = float(accuracy_score(yte, majority.predict(Xte)))
    base_supplier = metrics(yte, SupplierPrior().fit(Xtr, ytr).predict_proba(Xte))

    # 3. Permutation importance on the hold-out (drop in ROC-AUC when a feature is shuffled).
    imp = permutation_importance(model, Xte, yte, scoring="roc_auc", n_repeats=20, random_state=42)
    importance = sorted(({"feature": f, "auc_drop": float(m), "std": float(s)}
                         for f, m, s in zip(FEATURES, imp.importances_mean, imp.importances_std)),
                        key=lambda r: -r["auc_drop"])

    # 4. Calibration: observed late-rate within predicted-probability bins.
    bins = pd.cut(pd.Series(p_time), [0, .3, .4, .5, .6, .7, 1.0], include_lowest=True)
    calib = (pd.DataFrame({"bin": bins.astype(str), "p": p_time, "y": yte.to_numpy()})
             .groupby("bin", observed=True).agg(rows=("y", "size"), mean_predicted=("p", "mean"), observed_late_rate=("y", "mean"))
             .round(3).reset_index().to_dict(orient="records"))

    leak = leakage_review(df)
    auc_edge = time_holdout["roc_auc"] - base_supplier["roc_auc"]
    verdict_notes = []
    if not ready:
        verdict_notes.append(f"Sample too small for reliable estimates (need >= {MIN_RELIABLE_ROWS} rows and >= {MIN_PER_CLASS} per class).")
    if synthetic:
        verdict_notes.append("Labels are simulated: scores show the pipeline works, not real-world accuracy.")
    if time_holdout["train_test_gap"] > 0.10:
        verdict_notes.append(f"Train/test accuracy gap {time_holdout['train_test_gap']:.2f} suggests overfitting.")
    if auc_edge < 0.02:
        verdict_notes.append("The model does not beat a simple per-supplier late-rate baseline; prefer the baseline.")
    if not all(f["passed"] for f in leak):
        verdict_notes.append("One or more leakage checks failed.")
    status = "NOT READY" if (not ready or not all(f["passed"] for f in leak) or auc_edge < 0.02) else "CANDIDATE"
    if synthetic and status == "CANDIDATE":
        status = "DEMO ONLY"

    report = {
        "dataset": path.name, "rows": n, "synthetic": bool(synthetic), "class_counts": {str(k): int(v) for k, v in per_class.items()},
        "chronological_holdout": time_holdout,
        "expanding_window_cv": {"folds": len(folds), "roc_auc_mean": float(np.nanmean(cv_auc)) if cv_auc else None,
                                 "roc_auc_std": float(np.nanstd(cv_auc)) if cv_auc else None,
                                 "accuracy_mean": float(np.mean(cv_acc)) if cv_acc else None},
        "shuffled_cv_roc_auc_mean": float(np.nanmean(shuf_auc)),
        "baselines": {"majority_class": base_major, "supplier_late_rate": base_supplier},
        "model_vs_supplier_baseline_auc_edge": float(auc_edge),
        "permutation_importance": importance, "calibration": calib,
        "leakage_review": leak, "readiness": {"status": status, "notes": verdict_notes},
    }
    REPORT_FILE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\nChronological hold-out (train oldest {cut}, test newest {n - cut})")
    print(f"  model        acc {time_holdout['accuracy']:.3f}  AUC {time_holdout['roc_auc']:.3f}  Brier {time_holdout['brier']:.3f}  train/test gap {time_holdout['train_test_gap']:.3f}")
    print(f"  majority     acc {base_major['accuracy']:.3f}  AUC {base_major['roc_auc']:.3f}")
    print(f"  supplier avg acc {base_supplier['accuracy']:.3f}  AUC {base_supplier['roc_auc']:.3f}")
    if cv_auc:
        print(f"Expanding-window CV AUC: {np.nanmean(cv_auc):.3f} ± {np.nanstd(cv_auc):.3f} over {len(folds)} folds | shuffled CV AUC {np.nanmean(shuf_auc):.3f}")
    print("\nTop permutation importances (AUC drop):")
    for r in importance[:4]:
        print(f"  {r['feature']:<20} {r['auc_drop']:+.4f}")
    print("\nLeakage review:")
    for f in leak:
        print(f"  {'PASS' if f['passed'] else 'FAIL'} | {f['check']} — {f['detail']}")
    print(f"\nReadiness: {status}")
    for note in verdict_notes:
        print(f"  - {note}")

    if METADATA_FILE.exists():
        meta = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
        meta["validation"] = {
            "status": status, "rows": n,
            "time_holdout_roc_auc": round(time_holdout["roc_auc"], 3), "time_holdout_accuracy": round(time_holdout["accuracy"], 3),
            "cv_roc_auc_mean": round(report["expanding_window_cv"]["roc_auc_mean"], 3) if cv_auc else None,
            "supplier_baseline_roc_auc": round(base_supplier["roc_auc"], 3), "majority_baseline_accuracy": round(base_major["accuracy"], 3),
            "train_test_gap": round(time_holdout["train_test_gap"], 3),
            "leakage_checks_passed": all(f["passed"] for f in leak),
            "top_features": [r["feature"] for r in importance[:3]], "notes": verdict_notes,
        }
        METADATA_FILE.write_text(json.dumps(meta, indent=4), encoding="utf-8")
        print(f"\nValidation summary merged into {METADATA_FILE.name}")
    print(f"Full report: {REPORT_FILE.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
