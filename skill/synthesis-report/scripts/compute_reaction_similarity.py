# -*- coding: utf-8 -*-
"""대상 반응과 성능이 측정된 참조 반응 집합 사이의 거리를 잰다 (Phase 4 §9).

왜 필요한가
  ReactionT5v2-yield 의 학습 데이터(ORD 전처리본)는 로컬에 없다. 따라서 학습
  분포와의 직접 거리는 잴 수 없다. 대신 '모델 성능을 실제로 측정한 반응 집합'
  (Buchwald-Hartwig held-out)과의 거리를 잰다. 이 거리가 멀면, 측정된 성능을
  대상 반응에 그대로 적용할 근거가 없다는 뜻이 된다.

  이 값은 학습 데이터와의 거리가 아니다. 그렇게 해석하지 않도록 결과에 적는다.

DRFP(Differential Reaction Fingerprint)로 반응을 인코딩하고 Tanimoto 를 쓴다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def tanimoto(a, b):
    i = len(a & b)
    u = len(a | b)
    return i / u if u else 0.0


def to_set(bits):
    return set(int(x) for x in bits)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True,
                    help="대상 반응 JSON (reactant/product 포함)")
    ap.add_argument("--reference", required=True,
                    help="참조 반응 JSON (성능을 측정한 집합)")
    ap.add_argument("--output", required=True)
    ap.add_argument("--reference-label", default="BH Test1 held-out")
    ap.add_argument("--n-bits", type=int, default=2048)
    ap.add_argument("--radius", type=int, default=3)
    args = ap.parse_args(argv)

    from drfp import DrfpEncoder

    def load(p):
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    tg = load(args.targets)
    rf = load(args.reference)

    def rxn(r):
        return "%s>>%s" % (r["reactant"], r["product"])

    t_rxn = [rxn(r) for r in tg]
    r_rxn = [rxn(r) for r in rf]
    print("대상 %d건 / 참조 %d건 인코딩" % (len(t_rxn), len(r_rxn)), flush=True)

    t_fp = DrfpEncoder.encode(t_rxn, n_folded_length=args.n_bits,
                              radius=args.radius, include_hydrogens=True)
    r_fp = DrfpEncoder.encode(r_rxn, n_folded_length=args.n_bits,
                              radius=args.radius, include_hydrogens=True)
    t_sets = [to_set([i for i, v in enumerate(f) if v]) for f in t_fp]
    r_sets = [to_set([i for i, v in enumerate(f) if v]) for f in r_fp]
    print("인코딩 완료", flush=True)

    # 참조 집합 내부의 최근접 유사도 분포 (비교 눈금)
    import random
    random.seed(42)
    idx = random.sample(range(len(r_sets)), min(300, len(r_sets)))
    ref_nn = []
    for i in idx:
        best = 0.0
        for j in range(len(r_sets)):
            if j == i:
                continue
            s = tanimoto(r_sets[i], r_sets[j])
            if s > best:
                best = s
        ref_nn.append(best)
    ref_nn.sort()

    recs = []
    for r, ts in zip(tg, t_sets):
        best, bi = 0.0, -1
        for j, rs in enumerate(r_sets):
            s = tanimoto(ts, rs)
            if s > best:
                best, bi = s, j
        recs.append({
            "id": r.get("id"),
            "reaction_id": r.get("reaction_id"),
            "reaction_class": r.get("reaction_class"),
            "max_tanimoto_to_reference": round(best, 6),
            "nearest_reference_id": rf[bi].get("id") if bi >= 0 else None,
            "nearest_reference_reaction": r_rxn[bi] if bi >= 0 else None,
        })
        if len(recs) % 50 == 0:
            print("  %d/%d" % (len(recs), len(t_sets)), flush=True)

    vals = sorted(x["max_tanimoto_to_reference"] for x in recs)
    n = len(vals)

    def pct(v, q):
        return v[min(len(v) - 1, int(len(v) * q))]

    doc = {
        "method": {
            "fingerprint": "DRFP (Differential Reaction Fingerprint)",
            "n_folded_length": args.n_bits,
            "radius": args.radius,
            "similarity": "Tanimoto",
        },
        "reference_set": {
            "label": args.reference_label,
            "count": len(r_rxn),
            "meaning": ("이 모델의 성능을 실제로 측정한 반응 집합이다. "
                        "학습 데이터가 아니다."),
        },
        "interpretation_warning": (
            "이 유사도는 학습 데이터와의 거리가 아니라 '성능이 측정된 집합'과의 "
            "거리다. 값이 낮다는 것은 대상 반응 근처에서 모델 성능을 확인한 적이 "
            "없다는 뜻이며, 모델이 틀렸다는 증명도 맞다는 증명도 아니다."),
        "reference_internal_nearest_neighbor": {
            "n_sampled": len(ref_nn),
            "min": round(ref_nn[0], 6),
            "p05": round(pct(ref_nn, 0.05), 6),
            "median": round(pct(ref_nn, 0.5), 6),
            "max": round(ref_nn[-1], 6),
            "note": "참조 집합 안에서 서로 얼마나 가까운지의 눈금이다.",
        },
        "target_to_reference": {
            "count": n,
            "min": round(vals[0], 6),
            "p25": round(pct(vals, 0.25), 6),
            "median": round(pct(vals, 0.5), 6),
            "p75": round(pct(vals, 0.75), 6),
            "max": round(vals[-1], 6),
        },
        "targets": recs,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("\n참조 집합 내부 최근접 유사도: 중앙값 %.4f (최소 %.4f)"
          % (doc["reference_internal_nearest_neighbor"]["median"],
             doc["reference_internal_nearest_neighbor"]["min"]))
    print("대상->참조 최대 유사도: 중앙값 %.4f (범위 %.4f~%.4f)"
          % (doc["target_to_reference"]["median"], vals[0], vals[-1]))
    print("저장: %s" % args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
