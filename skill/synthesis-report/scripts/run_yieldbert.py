#!/usr/bin/env python
"""Yield-BERT(rxn_yields) 체크포인트를 불러 CPU로 추론하고 적용 가능성을 판정한다.

저장소의 학습 코드를 그대로 따른다.
  - 반응 SMILES 생성: rxn_yields/data.py 의 generate_buchwald_hartwig_rxns 를 파일에서 직접 불러 쓴다.
  - 분할: df.iloc[:split-1] 가 학습, df.iloc[split-1:] 가 held-out (launch_buchwald_hartwig_training.py)
  - 라벨 정규화: (y - 학습평균) / 학습표준편차. 역변환은 pred * std + mean.
  - max_seq_length 는 체크포인트의 model_args.json 값을 따른다.

세 가지를 한다.
  1. held-out(학습에 쓰이지 않은) 반응으로 추론이 정상인지 확인하고 MAE·R²를 잰다.
  2. 그중 일부를 대조군으로 남긴다.
  3. 목표 물질 경로의 각 단계를 추론하고 적용 가능성을 판정한다.

모델이 숫자를 내는 것과 그 숫자가 수율인 것은 다르다. 학습 범위 밖이면
applicable_as_yield_prediction 을 false 로 두고 accepted_yield_percent 를 null 로 둔다.

사용:
  python run_yieldbert.py --dir results/vortioxetine --repo <rxn_yields 경로>
"""
import argparse
import hashlib
import importlib.util
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from transformers import BertForSequenceClassification

RDLogger.DisableLog("rdApp.*")

CKPT_REL = "trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10"
DATA_REL = "data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx"
SHEET = "FullCV_01"
SPLIT = 2768                       # launch_buchwald_hartwig_training.py 의 NAME_SPLIT 값
# 학습 입력에 반드시 들어가는 고정 성분 (data.py 참조)
FIXED_AMINE = "Cc1ccc(N)cc1"       # 4-메틸아닐린. 학습 데이터에서 아민은 이것 하나뿐이다
PD_CATALYST_FRAGMENT = "[Pd]"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_repo_module(repo, rel, name):
    """저장소의 모듈을 파일 경로로 직접 불러온다(패키지 설치 없이 원본 코드를 쓴다)."""
    path = Path(repo) / rel
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def get_tokenizer(ckpt):
    """저장소가 쓰는 SmilesTokenizer. 없으면 명확히 실패한다(다른 토크나이저로 대체하지 않는다)."""
    try:
        from rxnfp.tokenization import SmilesTokenizer
    except ImportError as exc:
        raise SystemExit("rxnfp.tokenization.SmilesTokenizer 를 불러오지 못했다: %s" % exc)
    return SmilesTokenizer(vocab_file=str(Path(ckpt) / "vocab.txt"), do_lower_case=False)


def predict(model, tok, texts, mean, std, max_len, batch=16):
    """정규화된 출력을 수율(%)로 역변환해 돌려준다."""
    out, diag = [], []
    model.eval()
    for i in range(0, len(texts), batch):
        chunk = texts[i:i + batch]
        enc = tok(chunk, truncation=True, max_length=max_len, padding=True,
                  return_tensors="pt")
        with torch.no_grad():
            logits = model(**enc).logits.squeeze(-1)
        for j, t in enumerate(chunk):
            ids = tok(t, truncation=False)["input_ids"]
            unk = [k for k in ids if k == tok.unk_token_id]
            z = float(logits[j].item())
            out.append(z * std + mean)
            diag.append({"normalized_model_output": z,
                         "token_count_without_special_tokens": len(ids) - 2,
                         "unknown_token_count": len(unk),
                         "input_truncated": len(ids) > max_len})
    return out, diag


def morgan(smiles, gen):
    m = Chem.MolFromSmiles(smiles)
    return gen.GetFingerprint(m) if m is not None else None


def reaction_fp(rxn, gen):
    """반응물 전체를 한 분자로 보고 지문을 만든다(유사도 비교용)."""
    left = rxn.split(">>")[0]
    return morgan(left, gen)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path, help="results/<이름> 폴더")
    ap.add_argument("--repo", required=True, type=Path, help="rxn_yields 저장소 경로")
    ap.add_argument("--controls", type=int, default=3, help="보고에 남길 대조군 수")
    ap.add_argument("--heldout-limit", type=int, default=0,
                    help="held-out 평가에 쓸 최대 반응 수(0이면 전부)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    raw = args.dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    ckpt = args.repo / CKPT_REL
    data_path = args.repo / DATA_REL
    for p in (ckpt, data_path):
        if not p.exists():
            raise SystemExit("필요한 파일이 없다: %s" % p)

    margs = json.loads((ckpt / "model_args.json").read_text(encoding="utf-8"))
    max_len = int(margs.get("max_seq_length", 300))

    # ---- 저장소 코드로 학습 반응 SMILES를 만든다 ----
    data_mod = load_repo_module(args.repo, "rxn_yields/data.py", "rxn_yields_data")
    df = pd.read_excel(data_path, sheet_name=SHEET)
    df["rxn"] = data_mod.generate_buchwald_hartwig_rxns(df)
    train_df = df.iloc[:SPLIT - 1][["rxn", "Output"]]
    test_df = df.iloc[SPLIT - 1:][["rxn", "Output"]]
    mean = float(train_df["Output"].mean())
    std = float(train_df["Output"].std())

    # ---- 체크포인트 로딩 ----
    model = BertForSequenceClassification.from_pretrained(str(ckpt), num_labels=1)
    tok = get_tokenizer(ckpt)

    # ---- 1. held-out 평가 ----
    held = test_df if not args.heldout_limit else test_df.iloc[:args.heldout_limit]
    print("held-out %d건 추론 중 ..." % len(held), flush=True)
    preds, diag = predict(model, tok, held["rxn"].tolist(), mean, std, max_len)
    truth = held["Output"].to_numpy(dtype=float)
    pred_arr = np.asarray(preds, dtype=float)
    err = np.abs(pred_arr - truth)
    ss_res = float(((truth - pred_arr) ** 2).sum())
    ss_tot = float(((truth - truth.mean()) ** 2).sum())
    heldout = {
        "sheet": SHEET, "split_index": SPLIT,
        "train_samples": int(len(train_df)), "heldout_samples": int(len(held)),
        "train_mean_percent": mean, "train_std_percent": std,
        "mae_percentage_points": float(err.mean()),
        "rmse_percentage_points": float(np.sqrt(((pred_arr - truth) ** 2).mean())),
        "r2": (1 - ss_res / ss_tot) if ss_tot else None,
        "overlap_with_training": 0,
        "overlap_check": "학습은 iloc[:%d], 평가는 iloc[%d:] 로 행이 겹치지 않는다"
                         % (SPLIT - 1, SPLIT - 1),
    }
    print("   MAE %.2f %%p, RMSE %.2f %%p, R² %.4f"
          % (heldout["mae_percentage_points"], heldout["rmse_percentage_points"],
             heldout["r2"]), flush=True)

    controls = []
    for k in range(min(args.controls, len(held))):
        controls.append({
            "label": "ABCDEFGH"[k],
            "reaction_smiles": held["rxn"].iloc[k],
            "true_yield_percent": float(truth[k]),
            "predicted_yield_percent": float(pred_arr[k]),
            "absolute_error_percentage_points": float(err[k]),
            "in_checkpoint_reaction_class": True,
            "control_role": "학습에 쓰이지 않은 같은 반응 유형의 실행 대조군",
            **diag[k],
        })

    # ---- 2. 경로 단계 추론 ----
    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    steps.sort(key=lambda s: s["forward_step"])
    validation_path = raw / "route_validation.json"
    bond_changes = {}
    if validation_path.exists():
        for e in json.loads(validation_path.read_text(encoding="utf-8"))["steps"]:
            bond_changes[e["unique_reaction_id"]] = e.get("formal_bond_changes", {})

    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    train_fps = [(r, reaction_fp(r, gen)) for r in train_df["rxn"].tolist()]
    train_fps = [(r, fp) for r, fp in train_fps if fp is not None]
    train_yields = train_df["Output"].tolist()

    route_texts = [s["forward_reaction_smiles"] for s in steps]
    route_preds, route_diag = predict(model, tok, route_texts, mean, std, max_len)

    results = []
    for s, p, d in zip(steps, route_preds, route_diag):
        rxn = s["forward_reaction_smiles"]
        left = rxn.split(">>")[0].split(".")
        changes = bond_changes.get(s["unique_reaction_id"], {})
        formed = set(changes.get("formed", {}))
        broken = set(changes.get("broken", {}))
        forms_cn = any(k.startswith("C-N") for k in formed)
        breaks_halide = any(k.startswith(("Br-C", "C-Br", "C-I", "C-Cl", "Cl-C", "C-F")) for k in broken)
        is_cn_coupling = bool(forms_cn and breaks_halide)

        has_amine_of_training = FIXED_AMINE in [Chem.MolToSmiles(Chem.MolFromSmiles(x))
                                                for x in left if Chem.MolFromSmiles(x)]
        has_catalyst = PD_CATALYST_FRAGMENT in rxn
        n_components = len(left)
        schema_match = bool(has_catalyst and has_amine_of_training and n_components >= 6)

        fp = reaction_fp(rxn, gen)
        nearest = []
        if fp is not None:
            sims = DataStructs.BulkTanimotoSimilarity(fp, [f for _, f in train_fps])
            order = np.argsort(sims)[::-1][:3]
            nearest = [{"similarity": float(sims[i]),
                        "training_reaction_smiles": train_fps[i][0],
                        "training_yield_percent": float(train_yields[i])} for i in order]

        reasons = []
        if is_cn_coupling:
            reasons.append("형식적 결합 변화는 아릴 할로젠화물의 C–할로젠 절단과 C–N 생성으로, "
                           "체크포인트가 학습한 Buchwald–Hartwig 커플링과 같은 결합 변화다.")
        else:
            reasons.append("형식적 결합 변화가 C–N 커플링이 아니다. 체크포인트의 학습 반응 유형과 다르다.")
        if not has_amine_of_training:
            reasons.append("학습 데이터의 아민은 4-메틸아닐린 하나뿐인데 이 단계의 아민 성분이 다르다.")
        if not has_catalyst:
            reasons.append("학습 입력에 반드시 들어가는 팔라듐 촉매·리간드·염기·첨가제가 입력에 없다.")
        applicable = bool(is_cn_coupling and schema_match)

        results.append({
            "step_id": s["unique_reaction_id"],
            "forward_step": s["forward_step"],
            "reaction_smiles": rxn,
            "model_input_reaction_smiles": rxn,
            "model_input_variant": "structure_only_original",
            "checkpoint": CKPT_REL,
            "reaction_type_in_domain": is_cn_coupling,
            "formal_bond_changes": changes,
            "input_schema_match": schema_match,
            "input_component_count": n_components,
            "contains_training_fixed_amine": has_amine_of_training,
            "contains_palladium_catalyst": has_catalyst,
            "conditions_present_in_route_input": has_catalyst,
            "substrate_similarity": {
                "metric": "Morgan radius 2, 2048 bit, 반응물 전체 Tanimoto",
                "max_similarity_to_training": nearest[0]["similarity"] if nearest else None,
                "nearest_training_reactions": nearest,
            },
            "raw_model_output_percent": float(p),
            "applicable_as_yield_prediction": applicable,
            "accepted_yield_percent": float(p) if applicable else None,
            "applicability_reason": " ".join(reasons),
            "result_source": "model_inference" if applicable else "diagnostic_only",
            "status": "success",
            **d,
        })

    payload = {
        "run_id": "yieldbert-%s" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "generated_at": now(),
        "model": "Yield-BERT (rxn_yields) Buchwald-Hartwig FullCV_01 checkpoint-1730-epoch-10",
        "repository": "https://github.com/rxn4chemistry/rxn_yields",
        "checkpoint": CKPT_REL,
        "checkpoint_sha256": {
            "config.json": sha256_of(ckpt / "config.json"),
            "pytorch_model.bin": sha256_of(ckpt / "pytorch_model.bin"),
            "vocab.txt": sha256_of(ckpt / "vocab.txt"),
        },
        "training_data": DATA_REL,
        "training_data_sha256": sha256_of(data_path),
        "training_reaction_class": "Buchwald-Hartwig coupling",
        "training_input_schema": "아릴 할로젠화물 . 4-메틸아닐린 . 팔라듐 촉매 . 리간드 . 염기 . 첨가제 >> 생성물",
        "training_amine_is_fixed": FIXED_AMINE,
        "max_seq_length": max_len,
        "label_normalization": "(y - 학습평균) / 학습표준편차, 역변환 pred * std + mean",
        "train_mean_percent": mean,
        "train_std_percent": std,
        "held_out_evaluation": heldout,
        "held_out_in_domain_controls": controls,
        "route_step_results": results,
        "applicable_route_step_count": sum(1 for r in results
                                           if r["applicable_as_yield_prediction"]),
        "route_ranking_permitted": False,
        "seed": args.seed,
        "device": "cpu",
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(),
                     "torch": torch.__version__,
                     "transformers": __import__("transformers").__version__,
                     "rdkit": Chem.rdBase.rdkitVersion},
    }
    (raw / "yieldbert_route_results.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n경로 단계 판정:")
    for r in results:
        print("  %s %d단계 원시출력 %.2f%% | 반응유형 범위내 %s | 입력스키마 일치 %s | 최대유사도 %.4f -> 적용 %s"
              % (r["step_id"], r["forward_step"], r["raw_model_output_percent"],
                 r["reaction_type_in_domain"], r["input_schema_match"],
                 r["substrate_similarity"]["max_similarity_to_training"] or 0.0,
                 r["applicable_as_yield_prediction"]))
    print("적용 가능 단계 수: %d / %d" % (payload["applicable_route_step_count"], len(results)))
    print("저장:", raw / "yieldbert_route_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
