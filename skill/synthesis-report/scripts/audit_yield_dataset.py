# -*- coding: utf-8 -*-
"""ReactionT5v2-yield 의 학습 데이터(ORD 전처리본)를 감사한다 (Phase 4 §5, §9).

묻는 것
  1. 수율 라벨이 실제로 붙은 반응이 몇 건인가. 분포는 어떤가.
  2. 대상 반응이 속한 반응 유형이 학습 데이터에 있는가.
     - 아릴 C-S 결합 형성 (아릴 싸이오에터)
     - 피페라진 고리 형성 / N-아릴피페라진
  3. 평가에 쓴 Buchwald-Hartwig 반응이 학습 분할에 들어 있는가 (§10B 중복 확인).
  4. 대상 357개 반응이 학습 분할에 그대로 들어 있는가.

반응 유형 판정은 생성물과 반응물의 부분구조로 한다. 실험으로 확인된 반응명이
아니라 구조 기반 후보 분류다.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

csv.field_size_limit(10 ** 9)

# 생성물에서 찾는 구조
PRODUCT_SMARTS = {
    "aryl_thioether": "c-[SX2]-[#6]",          # 아릴 싸이오에터 (C-S)
    "diaryl_thioether": "c-[SX2]-c",
    "piperazine_ring": "C1CN([#1,#6])CCN1",    # 피페라진 고리
    "n_aryl_piperazine": "c-N1CCNCC1",
    "biaryl_amine": "c-[NX3]-c",
    "amide": "[CX3](=O)[NX3]",
}
# 반응물에서 찾는 구조
REACTANT_SMARTS = {
    "free_thiol": "[SX2H1]",
    "aryl_halide": "c-[F,Cl,Br,I]",
    "bis_chloroethyl_amine": "ClCC[NX3]CCCl",
    "primary_aryl_amine": "c-[NX3;H2]",
}


def compile_smarts():
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    return ({k: Chem.MolFromSmarts(v) for k, v in PRODUCT_SMARTS.items()},
            {k: Chem.MolFromSmarts(v) for k, v in REACTANT_SMARTS.items()})


def canon(smiles):
    from rdkit import Chem
    if not smiles or not smiles.strip():
        return None
    m = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(m) if m is not None else None


def rxn_key(reactant, product):
    """정규화한 반응 키. 중복 확인에 쓴다."""
    from rdkit import Chem
    rs = []
    for p in (reactant or "").split("."):
        p = p.strip()
        if not p:
            continue
        m = Chem.MolFromSmiles(p)
        if m is None:
            return None
        rs.append(Chem.MolToSmiles(m))
    pm = Chem.MolFromSmiles((product or "").strip())
    if pm is None or not rs:
        return None
    return "%s>>%s" % (".".join(sorted(rs)), Chem.MolToSmiles(pm))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--prefix",
                    default="all_ord_reaction_uniq_with_attr20240506_v3")
    ap.add_argument("--targets", required=True)
    ap.add_argument("--bh-reference", default=None)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=0,
                    help="0 이면 전체. 시험용으로만 줄인다.")
    args = ap.parse_args(argv)

    from rdkit import Chem
    psm, rsm = compile_smarts()

    # 대상 반응 키
    with open(args.targets, encoding="utf-8") as fh:
        targets = json.load(fh)
    tkeys = {}
    for t in targets:
        k = rxn_key(t["reactant"], t["product"])
        if k:
            tkeys.setdefault(k, []).append(t.get("reaction_id") or t.get("id"))
    print("대상 반응 키 %d개" % len(tkeys), flush=True)

    bkeys = {}
    if args.bh_reference:
        with open(args.bh_reference, encoding="utf-8") as fh:
            for b in json.load(fh):
                k = rxn_key(b["reactant"], b["product"])
                if k:
                    bkeys.setdefault(k, []).append(b.get("id"))
        print("BH 참조 반응 키 %d개" % len(bkeys), flush=True)

    splits = {}
    hits_target = {}
    hits_bh = {}

    for split in ("train", "valid", "test"):
        path = os.path.join(args.data_dir, "%s_%s.csv" % (args.prefix, split))
        if not os.path.exists(path):
            print("없음: %s" % path)
            continue
        print("\n=== %s 읽는 중 ===" % split, flush=True)
        n = 0
        n_yield = 0
        yields = []
        feat = {k: 0 for k in list(PRODUCT_SMARTS) + list(REACTANT_SMARTS)}
        feat_yield = {k: 0 for k in feat}
        combo = {"aryl_CS_coupling_candidate": 0,
                 "piperazine_ring_formation_candidate": 0,
                 "n_aryl_piperazine_formation_candidate": 0}
        combo_yield = {k: 0 for k in combo}
        combo_yields = {k: [] for k in combo}
        bad = 0
        with open(path, encoding="utf-8", newline="") as fh:
            rd = csv.DictReader(fh)
            for row in rd:
                n += 1
                if args.limit and n > args.limit:
                    break
                if n % 50000 == 0:
                    print("  %d행" % n, flush=True)
                ytxt = (row.get("YIELD") or "").strip()
                y = None
                if ytxt:
                    try:
                        y = float(ytxt)
                        n_yield += 1
                        yields.append(y)
                    except ValueError:
                        pass
                react = row.get("REACTANT") or ""
                prod = row.get("PRODUCT") or ""
                pm = Chem.MolFromSmiles(prod) if prod.strip() else None
                rm = Chem.MolFromSmiles(react) if react.strip() else None
                if pm is None or rm is None:
                    bad += 1
                    continue
                pf = {k: pm.HasSubstructMatch(v) for k, v in psm.items()}
                rf = {k: rm.HasSubstructMatch(v) for k, v in rsm.items()}
                for k, v in list(pf.items()) + list(rf.items()):
                    if v:
                        feat[k] += 1
                        if y is not None:
                            feat_yield[k] += 1
                c = {
                    "aryl_CS_coupling_candidate":
                        pf["aryl_thioether"] and
                        (rf["free_thiol"] or rf["aryl_halide"]),
                    "piperazine_ring_formation_candidate":
                        pf["piperazine_ring"] and rf["bis_chloroethyl_amine"],
                    "n_aryl_piperazine_formation_candidate":
                        pf["n_aryl_piperazine"] and rf["aryl_halide"],
                }
                for k, v in c.items():
                    if v:
                        combo[k] += 1
                        if y is not None:
                            combo_yield[k] += 1
                            combo_yields[k].append(y)
                if tkeys or bkeys:
                    key = rxn_key(react, prod)
                    if key and key in tkeys:
                        hits_target.setdefault(key, []).append(
                            {"split": split, "id": row.get("id"), "yield": y})
                    if key and key in bkeys:
                        hits_bh.setdefault(key, []).append(
                            {"split": split, "id": row.get("id"), "yield": y})
        ys = sorted(yields)
        m = sum(ys) / len(ys) if ys else None
        sd = (math.sqrt(sum((x - m) ** 2 for x in ys) / (len(ys) - 1))
              if len(ys) > 1 else None)
        splits[split] = {
            "rows": n if not args.limit else min(n, args.limit),
            "rows_with_yield": n_yield,
            "yield_fraction": round(n_yield / n, 6) if n else None,
            "unparsable_rows": bad,
            "yield_stats": {
                "min": ys[0] if ys else None, "max": ys[-1] if ys else None,
                "mean": round(m, 4) if m else None,
                "sd": round(sd, 4) if sd else None,
                "p25": ys[len(ys) // 4] if ys else None,
                "median": ys[len(ys) // 2] if ys else None,
                "p75": ys[3 * len(ys) // 4] if ys else None,
            },
            "yield_histogram_10pct": (
                [sum(1 for x in ys if i * 10 <= x < (i + 1) * 10)
                 for i in range(10)] + [sum(1 for x in ys if x >= 100)]
                if ys else None),
            "substructure_counts": feat,
            "substructure_counts_with_yield": feat_yield,
            "reaction_type_candidates": combo,
            "reaction_type_candidates_with_yield": combo_yield,
            "reaction_type_yield_stats": {
                k: ({"n": len(v),
                     "mean": round(sum(v) / len(v), 4),
                     "min": min(v), "max": max(v)} if v else {"n": 0})
                for k, v in combo_yields.items()
            },
        }
        print("  %s: %d행, 수율 있는 행 %d (%.1f%%)"
              % (split, splits[split]["rows"], n_yield,
                 100.0 * n_yield / max(1, n)))
        for k, v in combo.items():
            print("    %-42s %6d건 (수율 있는 것 %d)"
                  % (k, v, combo_yield[k]))

    os.makedirs(args.output_dir, exist_ok=True)
    doc = {
        "dataset": {
            "name": "ORD preprocessed (ReactionT5v2 학습용)",
            "source_url": ("https://drive.google.com/file/d/"
                           "1JozA2OlByfZ-ILt5H5YrTjLJvSvD8xdL/view"),
            "source_note": ("ReactionT5v2 저장소 README 의 Dataset 절이 "
                            "가리키는 파일이다."),
            "file_prefix": args.prefix,
            "columns": ["id", "CATALYST", "REACTANT", "REAGENT", "SOLVENT",
                        "INTERNAL_STANDARD", "NoData", "PRODUCT", "YIELD",
                        "TEMP"],
        },
        "classification_basis": ("생성물·반응물의 부분구조(SMARTS) 기반 후보 "
                                 "분류다. 실험으로 확정된 반응명이 아니다."),
        "product_smarts": PRODUCT_SMARTS,
        "reactant_smarts": REACTANT_SMARTS,
        "splits": splits,
        "target_overlap": {
            "target_keys": len(tkeys),
            "matched_keys": len(hits_target),
            "matches": {k: {"reaction_ids": tkeys[k], "rows": v}
                        for k, v in hits_target.items()},
            "note": ("대상 반응이 학습/검증/시험 분할에 그대로 들어 있는지 "
                     "확인한 결과다."),
        },
        "bh_overlap": {
            "reference_keys": len(bkeys),
            "matched_keys": len(hits_bh),
            "matched_rows": sum(len(v) for v in hits_bh.values()),
            "note": ("Buchwald-Hartwig 평가셋이 학습 분할과 겹치는지 확인한 "
                     "결과다. 겹친다면 그 평가를 독립 검증이라 부를 수 없다."),
        },
    }
    out = os.path.join(args.output_dir, "dataset_audit.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("\n저장: %s" % out)
    print("대상 반응 중 학습 데이터에 그대로 있는 것: %d / %d"
          % (len(hits_target), len(tkeys)))
    print("BH 평가셋 중 학습 데이터에 있는 것: %d / %d (행 %d)"
          % (len(hits_bh), len(bkeys), sum(len(v) for v in hits_bh.values())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
