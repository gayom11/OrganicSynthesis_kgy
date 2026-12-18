#!/usr/bin/env python
"""DRFP 지문 + 랜덤 포레스트 회귀를 학습하고 held-out 성능을 잰 뒤 경로 단계에 적용한다.

DRFP 자체는 반응 지문 생성 도구이며 단독으로 수율을 예측하는 모델이 아니다.
수율 숫자는 이 스크립트가 학습시키는 랜덤 포레스트 회귀가 낸다.

저장소의 공식 코드를 그대로 따른다.
  - 입력 반응 SMILES: reactant_smiles . solvent_smiles . base_smiles >> product_smiles
    (scripts/encoding/encode_az_reactions.py)
  - 지문: DrfpEncoder.encode(n_folded_length=2048, radius=3, rings=True, include_hydrogens=True)
  - 회귀: RandomForestRegressor(n_estimators=1000, random_state=42),
    train 과 valid 를 합쳐 학습하고 test 로 평가 (scripts/training/yield_prediction_az_rf.py)

경로 단계의 입력에는 용매·염기가 없다. 학습 입력 구성과 다르면 숫자를 수율로 쓰지 않는다.
나무 간 표준편차는 모델 내부 변동성이며 검증된 신뢰구간이나 실제 수율 오차가 아니다.

사용: python run_drfp.py --dir results/vortioxetine --repo <drfp 경로>
"""
import argparse
import gzip
import hashlib
import json
import pickle
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from drfp import DrfpEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

DATA_REL = "data/az/az-2048-3-true.pkl.gz"
CSV_REL = "data/az/az_no_rdkit.csv"
ENCODING = {"n_folded_length": 2048, "radius": 3, "rings": True, "include_hydrogens": True}
TREES = 1000
RANDOM_STATE = 42


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tanimoto_binary(a, B):
    """이진 지문 a 와 행렬 B 의 각 행 사이 Tanimoto."""
    a = (a > 0).astype(np.float32)
    Bb = (B > 0).astype(np.float32)
    inter = Bb @ a
    union = Bb.sum(axis=1) + a.sum() - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(union > 0, inter / union, 0.0)


def dataset_audit(repo, split_index, smi_tr, smi_te):
    """원본 CSV와 공식 분할을 직접 읽어 중복·누수를 센다.

    같은 반응 SMILES가 서로 다른 수율로 여러 번 들어 있으면 지문 기반 회귀가
    구별할 수 없는 오차 하한이 생긴다. 그 크기를 함께 잰다.
    """
    az = Path(repo) / "data" / "az"
    df = pd.read_csv(az / CSV_REL.split("/")[-1])
    df["smiles"] = (df.reactant_smiles + "." + df.solvent_smiles + "."
                    + df.base_smiles + ">>" + df.product_smiles)
    splits = pickle.load(open(az / "train_test_idxs.pickle", "rb"))
    tr_idx = splits["train_idx"][split_index + 1]
    te_idx = splits["test_idx"][split_index + 1]
    s_tr, s_te = set(df.iloc[tr_idx].smiles), set(df.iloc[te_idx].smiles)
    grouped = df.groupby("smiles")["yield"].agg(["count", "min", "max", "std"])
    repeated = grouped[grouped["count"] > 1]
    return {
        "source_csv": CSV_REL,
        "source_rows": int(len(df)),
        "unique_reaction_smiles": int(df.smiles.nunique()),
        "duplicate_rows": int(len(df) - df.smiles.nunique()),
        "reactions_appearing_more_than_once": int(len(repeated)),
        "max_repeats_of_one_reaction": int(df.smiles.value_counts().max()),
        "repeated_reaction_yield_spread": {
            "mean_std_percentage_points": float(repeated["std"].mean()),
            "max_range_percentage_points": float((repeated["max"] - repeated["min"]).max()),
            "note": "같은 반응 SMILES가 서로 다른 수율로 기록되어 있다. 지문만으로는 "
                    "이들을 구별할 수 없으므로 회귀 성능에 오차 하한이 생긴다.",
        },
        "official_split_index": split_index,
        "train_rows": int(len(tr_idx)),
        "test_rows": int(len(te_idx)),
        "row_index_overlap": int(len(set(tr_idx) & set(te_idx))),
        "reaction_smiles_overlap_train_test": int(len(s_tr & s_te)),
        "test_rows_whose_reaction_appears_in_train": int(df.iloc[te_idx].smiles.isin(s_tr).sum()),
        "validation_is_subsample_of_train": True,
        "validation_note": "encode_az_reactions.py 는 valid 를 train 에서 frac=0.1 로 다시 뽑는다. "
                           "따라서 train+valid 577건에는 train 행의 중복이 들어 있고 "
                           "고유 학습 행은 %d개다." % int(len(tr_idx)),
        "interpretation": "행 인덱스는 겹치지 않으나 반응 SMILES 수준에서는 겹친다. "
                          "공식 분할을 그대로 쓴 결과이며 분할을 바꾸지 않았다.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--repo", required=True, type=Path, help="drfp 저장소 경로")
    ap.add_argument("--split-index", type=int, default=0, help="공식 10분할 중 사용할 분할")
    ap.add_argument("--seed", type=int, default=RANDOM_STATE)
    args = ap.parse_args()

    raw = args.dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    data_path = args.repo / DATA_REL
    if not data_path.exists():
        raise SystemExit("데이터가 없다: %s" % data_path)

    with gzip.open(data_path, "rb") as f:
        folds = pickle.load(f)
    split = folds[args.split_index]

    X_tr = np.concatenate((split["train"]["X"], split["valid"]["X"]))
    y_tr = np.concatenate((split["train"]["y"], split["valid"]["y"]))
    X_te, y_te = split["test"]["X"], split["test"]["y"]
    smi_tr = np.concatenate((split["train"]["smiles"], split["valid"]["smiles"]))
    smi_te = split["test"]["smiles"]

    # 학습·평가 데이터 중복(누수) 확인
    overlap = sorted(set(smi_tr.tolist()) & set(smi_te.tolist()))
    audit = dataset_audit(args.repo, args.split_index, smi_tr, smi_te)
    (raw / "drfp_dataset_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("학습+검증 %d건, 시험 %d건, 반응 SMILES 중복 %d건"
          % (len(y_tr), len(y_te), len(overlap)), flush=True)
    print("   원본 %d행 중 고유 반응 %d개. 시험 %d행 가운데 %d행의 반응이 학습에도 있다."
          % (audit["source_rows"], audit["unique_reaction_smiles"],
             audit["test_rows"], audit["test_rows_whose_reaction_appears_in_train"]),
          flush=True)

    print("랜덤 포레스트 %d그루 학습 중 ..." % TREES, flush=True)
    model = RandomForestRegressor(n_estimators=TREES, random_state=args.seed, n_jobs=-1)
    model.fit(X_tr, y_tr)
    y_pred = model.predict(X_te)

    mae = float(mean_absolute_error(y_te, y_pred))
    r2 = float(r2_score(y_te, y_pred))
    rmse = float(np.sqrt(((y_pred - y_te) ** 2).mean()))
    baseline = float(np.mean(y_tr))
    baseline_mae = float(np.mean(np.abs(y_te - baseline)))

    metrics = {
        "run_id": "drfp-%s" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "generated_at": now(),
        "model": "DRFP 2048/radius-3/rings/H-포함 + 랜덤 포레스트 %d그루" % TREES,
        "repository": "https://github.com/reymond-group/drfp",
        "dataset": "reymond-group/drfp 에 포함된 AstraZeneca ELN 수율 데이터",
        "dataset_path": DATA_REL,
        "dataset_sha256": sha256_of(data_path),
        "official_split_index": args.split_index,
        "train_plus_validation_samples": int(len(y_tr)),
        "test_samples": int(len(y_te)),
        "train_test_reaction_smiles_overlap": len(overlap),
        "leakage_check": "학습+검증과 시험의 반응 SMILES 교집합 수를 센다. 0이면 중복 없음.",
        "fingerprint_dimensions": ENCODING["n_folded_length"],
        "encoding": ENCODING,
        "random_forest_trees": TREES,
        "random_state": args.seed,
        "drfp_random_forest_mae_percentage_points": mae,
        "drfp_random_forest_rmse_percentage_points": rmse,
        "drfp_random_forest_r2": r2,
        "mean_baseline_prediction_percent": baseline,
        "mean_baseline_mae_percentage_points": baseline_mae,
        "target_definition": "az_no_rdkit.csv 의 yield 열(%)",
        "training_input_schema": "reactant_smiles . solvent_smiles . base_smiles >> product_smiles",
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(),
                     "drfp": __import__("importlib.metadata", fromlist=["x"]).version("drfp"),
                     "scikit_learn": __import__("sklearn").__version__,
                     "numpy": np.__version__},
    }
    (raw / "drfp_heldout_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("   MAE %.2f %%p, RMSE %.2f %%p, R² %.4f (평균 예측 기준 MAE %.2f %%p)"
          % (mae, rmse, r2, baseline_mae), flush=True)

    # ---- 경로 단계 적용 ----
    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    steps.sort(key=lambda s: s["forward_step"])
    texts = [s["forward_reaction_smiles"] for s in steps]
    X_route = np.asarray(DrfpEncoder.encode(texts, **ENCODING), dtype=np.float32)

    per_tree = np.stack([t.predict(X_route) for t in model.estimators_])
    route_pred = model.predict(X_route)
    route_std = per_tree.std(axis=0)

    results = []
    for i, s in enumerate(steps):
        sims = tanimoto_binary(X_route[i], X_tr)
        order = np.argsort(sims)[::-1][:3]
        nearest = [{"similarity": float(sims[j]),
                    "training_reaction_smiles": str(smi_tr[j]),
                    "training_yield_percent": float(y_tr[j])} for j in order]
        # 학습 입력은 반응물·용매·염기를 모두 담는다. 경로 입력에는 조건 성분이 없다.
        conditions_present = False
        reason = ("AZ 모델은 반응물·용매·염기를 모두 담은 반응 SMILES로 학습했다. "
                  "이 단계의 입력은 전구체와 생성물뿐이라 학습 입력 구성과 다르다. "
                  "따라서 숫자는 분포 밖 진단값이며 수율 추정값이 아니다. "
                  "학습 데이터와의 최대 Tanimoto 유사도는 %.4f다." % nearest[0]["similarity"])
        results.append({
            "step_id": s["unique_reaction_id"],
            "forward_step": s["forward_step"],
            "reaction_smiles": s["forward_reaction_smiles"],
            "model_input_reaction_smiles": s["forward_reaction_smiles"],
            "model_input_variant": "structure_only_original",
            "nonzero_fingerprint_bits": int((X_route[i] > 0).sum()),
            "conditions_present_in_route_input": conditions_present,
            "input_schema_match": False,
            "substrate_similarity": {
                "metric": "DRFP 2048비트 이진 Tanimoto",
                "max_similarity_to_training": nearest[0]["similarity"],
                "nearest_training_reactions": nearest,
            },
            "raw_model_output_percent": float(route_pred[i]),
            "tree_prediction_standard_deviation_percentage_points": float(route_std[i]),
            "tree_std_interpretation": "랜덤 포레스트 나무 사이의 예측 분산이며 "
                                       "검증된 신뢰구간이나 실제 수율 오차가 아니다.",
            "applicable_as_yield_prediction": False,
            "accepted_yield_percent": None,
            "applicability_reason": reason,
            "result_source": "diagnostic_only",
            "status": "success",
        })

    payload = {
        "run_id": metrics["run_id"],
        "generated_at": now(),
        "model": metrics["model"],
        "model_role": "이 경로 입력에 대해서는 분포 밖 진단 출력일 뿐이다",
        "repository": metrics["repository"],
        "dataset": metrics["dataset"],
        "dataset_path": DATA_REL,
        "dataset_sha256": metrics["dataset_sha256"],
        "official_split_index": args.split_index,
        "encoding": ENCODING,
        "random_forest": {"trees": TREES, "random_state": args.seed},
        "training_input_schema": metrics["training_input_schema"],
        "held_out_control": {"samples": int(len(y_te)),
                             "mae_percentage_points": mae,
                             "rmse_percentage_points": rmse,
                             "r2": r2},
        "route_step_results": results,
        "applicable_route_step_count": 0,
        "route_ranking_permitted": False,
        "versions": metrics["versions"],
    }
    (raw / "drfp_route_results.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n경로 단계 판정:")
    for r in results:
        print("  %s %d단계 원시출력 %.2f%% (나무 표준편차 %.2f %%p) 최대유사도 %.4f -> 적용 %s"
              % (r["step_id"], r["forward_step"], r["raw_model_output_percent"],
                 r["tree_prediction_standard_deviation_percentage_points"],
                 r["substrate_similarity"]["max_similarity_to_training"],
                 r["applicable_as_yield_prediction"]))
    print("저장:", raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
