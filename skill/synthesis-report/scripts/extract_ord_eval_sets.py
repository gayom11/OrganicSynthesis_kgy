# -*- coding: utf-8 -*-
"""ORD test 분할에서 평가셋을 뽑는다 (Phase 4 §6, §9).

왜 test 분할인가
  ReactionT5v2 저장소의 수율 학습 명령은 train 을 학습에, valid 를 검증에 쓰고
  test 는 따로 둔다. 따라서 test 분할은 이 체크포인트가 학습에 쓰지 않은
  데이터다. Buchwald-Hartwig 평가셋과 달리 중복이 확인되지 않은 집합이다.

무엇을 뽑는가
  general    수율이 붙은 반응 무작위 표본 (전체 성능 기준)
  aryl_cs    아릴 C-S 결합 형성 후보 (대상 경로의 주 반응 유형과 같다)
  n_aryl_pz  N-아릴피페라진 형성 후보
  pz_ring    피페라진 고리 형성 후보

입력 구성은 공식 전처리와 같게 REACTANT / CATALYST+REAGENT / PRODUCT 를 쓴다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys

csv.field_size_limit(10 ** 9)

SMARTS = {
    "aryl_thioether": "c-[SX2]-[#6]",
    "piperazine_ring": "C1CN([#1,#6])CCN1",
    "n_aryl_piperazine": "c-N1CCNCC1",
    "free_thiol": "[SX2H1]",
    "aryl_halide": "c-[F,Cl,Br,I]",
    "bis_chloroethyl_amine": "ClCC[NX3]CCCl",
}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="ORD test 분할 CSV")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--general-size", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    pat = {k: Chem.MolFromSmarts(v) for k, v in SMARTS.items()}

    buckets = {"general": [], "aryl_cs": [], "n_aryl_pz": [], "pz_ring": []}
    n = n_yield = 0
    rnd = random.Random(args.seed)

    with open(args.csv, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            n += 1
            if n % 50000 == 0:
                print("  %d행 (수율 %d)" % (n, n_yield), flush=True)
            ytxt = (row.get("YIELD") or "").strip()
            if not ytxt:
                continue
            try:
                y = float(ytxt)
            except ValueError:
                continue
            if not (0.0 <= y <= 100.0):
                continue
            n_yield += 1
            react = (row.get("REACTANT") or "").strip()
            prod = (row.get("PRODUCT") or "").strip()
            if not react or not prod:
                continue
            rm = Chem.MolFromSmiles(react)
            pm = Chem.MolFromSmiles(prod)
            if rm is None or pm is None:
                continue
            cat = (row.get("CATALYST") or "").strip()
            rea = (row.get("REAGENT") or "").strip()
            rec = {
                "id": row.get("id"),
                "reactant": react,
                "product": prod,
                "catalyst": cat or None,
                "reagent": rea or None,
                "solvent_in_source": (row.get("SOLVENT") or "").strip() or None,
                "temp_in_source": (row.get("TEMP") or "").strip() or None,
                "true_yield": y,
                "split": "ord_test",
            }
            # 저수지 표본 추출
            if len(buckets["general"]) < args.general_size:
                buckets["general"].append(rec)
            else:
                j = rnd.randrange(n_yield)
                if j < args.general_size:
                    buckets["general"][j] = rec
            if (pm.HasSubstructMatch(pat["aryl_thioether"]) and
                    (rm.HasSubstructMatch(pat["free_thiol"]) or
                     rm.HasSubstructMatch(pat["aryl_halide"]))):
                buckets["aryl_cs"].append(dict(rec, bucket="aryl_cs"))
            if (pm.HasSubstructMatch(pat["n_aryl_piperazine"]) and
                    rm.HasSubstructMatch(pat["aryl_halide"])):
                buckets["n_aryl_pz"].append(dict(rec, bucket="n_aryl_pz"))
            if (pm.HasSubstructMatch(pat["piperazine_ring"]) and
                    rm.HasSubstructMatch(pat["bis_chloroethyl_amine"])):
                buckets["pz_ring"].append(dict(rec, bucket="pz_ring"))

    os.makedirs(args.output_dir, exist_ok=True)
    summary = {"total_rows": n, "rows_with_valid_yield": n_yield,
               "source_csv": os.path.basename(args.csv), "buckets": {}}
    for k, v in buckets.items():
        p = os.path.join(args.output_dir, "eval_input_ord_test_%s.json" % k)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(v, fh, ensure_ascii=False, indent=1)
        ys = [x["true_yield"] for x in v]
        summary["buckets"][k] = {
            "count": len(v),
            "yield_min": min(ys) if ys else None,
            "yield_max": max(ys) if ys else None,
            "yield_mean": round(sum(ys) / len(ys), 4) if ys else None,
        }
        print("%-12s %5d건  수율 %s"
              % (k, len(v),
                 ("%.1f~%.1f 평균 %.1f" % (min(ys), max(ys), sum(ys) / len(ys)))
                 if ys else "없음"))
    with open(os.path.join(args.output_dir, "ord_eval_sets_summary.json"),
              "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print("\n전체 %d행 중 유효 수율 %d행" % (n, n_yield))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
