# -*- coding: utf-8 -*-
"""경로 유사도를 정량화하고 필요하면 계층적 군집화를 수행한다.

목표 분자는 모든 경로에서 같으므로 목표 분자 유사도는 쓰지 않는다.
각 지표가 경로의 어떤 차이를 반영하는지 함께 기록한다.

입력: unique_routes.json , strategy_clusters.json
출력: route_similarity_matrix.csv , route_clusters.json , cluster_summary.csv ,
      clustering_methodology.md , similarity_components/*.csv
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

# 유사도 구성 요소와 가중치. 무엇을 반영하는지 함께 적는다.
COMPONENTS = [
    ("starting_material_identity", 0.25,
     "출발물질 집합이 얼마나 겹치는가 (동일 화합물 기준)"),
    ("starting_material_structure", 0.15,
     "출발물질의 구조적 유사도 (Morgan fingerprint Tanimoto 최대 매칭 평균). "
     "동일하지는 않지만 비슷한 출발물질을 쓰는 경우를 잡는다"),
    ("reaction_identity", 0.20,
     "완전히 같은 반응(고유 반응 식별자)을 얼마나 공유하는가"),
    ("reaction_class_multiset", 0.10,
     "반응 유형 구성(multiset)이 얼마나 비슷한가"),
    ("bond_change_sequence", 0.15,
     "정방향 결합 변화 서명의 순서가 얼마나 일치하는가 (반응 순서 차이를 반영)"),
    ("intermediate_identity", 0.15,
     "공통 중간체를 얼마나 공유하는가"),
]


def jaccard(a, b):
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return len(a & b) / float(len(a | b))


def multiset_similarity(a, b):
    ca, cb = Counter(a), Counter(b)
    inter = sum((ca & cb).values())
    union = sum((ca | cb).values())
    if union == 0:
        return 1.0
    return inter / float(union)


def sequence_similarity(a, b):
    """같은 자리의 값이 얼마나 일치하는지. 길이가 다르면 짧은 쪽 기준으로 보정."""
    if not a and not b:
        return 1.0
    n = max(len(a), len(b))
    if n == 0:
        return 1.0
    same = sum(1 for i in range(min(len(a), len(b))) if a[i] == b[i])
    return same / float(n)


def morgan_fp(smiles, cache):
    if smiles in cache:
        return cache[smiles]
    from rdkit import Chem
    from rdkit.Chem import rdFingerprintGenerator
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles)
    fp = None
    if m is not None:
        gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
        fp = gen.GetFingerprint(m)
    cache[smiles] = fp
    return fp


def structure_similarity(sms_a, sms_b, cache):
    """두 출발물질 집합 사이의 구조 유사도.

    각 출발물질에 대해 상대 집합에서 가장 비슷한 것의 Tanimoto 를 취해
    양방향 평균을 낸다. 해석 실패한 분자는 빼고 계산한다.
    """
    from rdkit import DataStructs
    fa = [morgan_fp(s, cache) for s in sms_a]
    fb = [morgan_fp(s, cache) for s in sms_b]
    fa = [f for f in fa if f is not None]
    fb = [f for f in fb if f is not None]
    if not fa or not fb:
        return None
    best_a = [max(DataStructs.TanimotoSimilarity(x, y) for y in fb) for x in fa]
    best_b = [max(DataStructs.TanimotoSimilarity(y, x) for x in fa) for y in fb]
    return (sum(best_a) / len(best_a) + sum(best_b) / len(best_b)) / 2.0


def route_profile(route):
    steps_forward = sorted(route["reactions"],
                           key=lambda x: -(x["depth_from_target"] or 0))
    return {
        "route_id": route["route_id"],
        "starting_materials": [s["canonical_smiles"]
                               for s in route["starting_materials"]],
        "reaction_ids": [s.get("reaction_id") for s in steps_forward],
        "reaction_classes": [s.get("reaction_class") or R.UNKNOWN
                             for s in steps_forward],
        "bond_signatures": [s.get("bond_change_signature") or R.UNKNOWN
                            for s in steps_forward],
        "intermediates": list(route["intermediate_smiles"]),
    }


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="경로 유사도 및 군집 분석")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--threshold", type=float, default=None,
                    help="계층적 군집화 거리 임계값. 지정하지 않으면 반응 유형 기반 "
                         "전략군과 가장 잘 맞는 임계값을 고른다")
    ap.add_argument("--linkage", default="average",
                    choices=["average", "complete", "single", "ward"])
    args = ap.parse_args(argv)

    out = args.output_dir
    uniq = R.read_json(os.path.join(out, "unique_routes.json"))
    routes = uniq["routes"]
    n = len(routes)
    profiles = [route_profile(r) for r in routes]
    ids = [p["route_id"] for p in profiles]

    if n < 2:
        # 경로가 하나뿐이면 군집화를 하지 않는다.
        R.write_json(os.path.join(out, "route_clusters.json"), OrderedDict([
            ("generated_at", R.utc_now()),
            ("route_count", n),
            ("clustering_performed", False),
            ("reason", "경로가 2개 미만이라 군집화를 수행하지 않았다"),
            ("clusters", []),
        ]))
        R.write_csv(os.path.join(out, "cluster_summary.csv"), [])
        R.write_csv(os.path.join(out, "route_similarity_matrix.csv"), [])
        with open(os.path.join(out, "clustering_methodology.md"), "w",
                  encoding="utf-8") as fh:
            fh.write("# 경로 군집 분석\n\n경로가 %d개뿐이라 군집화를 수행하지 "
                     "않았다.\n" % n)
        print("경로 %d개 — 군집화를 수행하지 않았다." % n)
        return 0

    fp_cache = {}
    # 구성 요소별 유사도 행렬
    comp = {name: [[1.0] * n for _ in range(n)] for name, _, _ in COMPONENTS}
    comp_missing = Counter()
    for i in range(n):
        for j in range(i + 1, n):
            a, b = profiles[i], profiles[j]
            vals = {
                "starting_material_identity":
                    jaccard(a["starting_materials"], b["starting_materials"]),
                "starting_material_structure":
                    structure_similarity(a["starting_materials"],
                                         b["starting_materials"], fp_cache),
                "reaction_identity": jaccard(a["reaction_ids"], b["reaction_ids"]),
                "reaction_class_multiset":
                    multiset_similarity(a["reaction_classes"], b["reaction_classes"]),
                "bond_change_sequence":
                    sequence_similarity(a["bond_signatures"], b["bond_signatures"]),
                "intermediate_identity":
                    jaccard(a["intermediates"], b["intermediates"]),
            }
            for k, v in vals.items():
                if v is None:
                    comp_missing[k] += 1
                    v = None
                comp[k][i][j] = comp[k][j][i] = v

    # 합성 유사도: 계산 가능한 구성 요소만 쓰고 유효 가중치를 다시 정규화
    sim = [[1.0] * n for _ in range(n)]
    eff_weight_min = 1.0
    for i in range(n):
        for j in range(i + 1, n):
            tot_w = 0.0
            acc = 0.0
            for name, w, _ in COMPONENTS:
                v = comp[name][i][j]
                if v is None:
                    continue
                acc += w * v
                tot_w += w
            if tot_w == 0:
                s = None
            else:
                s = acc / tot_w
                eff_weight_min = min(eff_weight_min, tot_w)
            sim[i][j] = sim[j][i] = s

    # 거리 = 1 - 유사도
    import numpy as np
    simarr = np.array([[1.0 if v is None else v for v in row] for row in sim],
                      dtype=float)
    dist = 1.0 - simarr
    np.fill_diagonal(dist, 0.0)
    dist = (dist + dist.T) / 2.0
    dist[dist < 0] = 0.0

    from scipy.cluster.hierarchy import linkage, fcluster, dendrogram
    from scipy.spatial.distance import squareform
    condensed = squareform(dist, checks=False)
    method = args.linkage
    Z = linkage(condensed, method=method)

    # 전략군(반응 유형 기반, 화학적으로 해석 가능한 분류)과 비교하기 위해 먼저 읽는다
    strat = R.read_json(os.path.join(out, "strategy_clusters.json"))
    strat_of = {a["route_id"]: a["cluster_id"] for a in strat["route_assignments"]}
    strat_name = {c["cluster_id"]: c["strategy_name"] for c in strat["clusters"]}

    def pair_agreement(lab):
        """두 경로가 같은 군집인지 여부가 전략군 분류와 일치하는 비율."""
        ok = tot = 0
        for i in range(n):
            for j in range(i + 1, n):
                tot += 1
                if (lab[i] == lab[j]) == (strat_of.get(ids[i]) == strat_of.get(ids[j])):
                    ok += 1
        return (ok / float(tot)) if tot else None

    # 임계값 안정성 검토. 전략군과의 일치도도 함께 본다.
    stability = []
    for t in [round(x * 0.05, 2) for x in range(1, 17)]:
        lab = fcluster(Z, t=t, criterion="distance")
        stability.append(OrderedDict([
            ("threshold", t),
            ("cluster_count", int(lab.max())),
            ("cluster_sizes", sorted(Counter(lab.tolist()).values(), reverse=True)),
            ("strategy_agreement_fraction", round(pair_agreement(lab), 4)),
        ]))

    # 임계값을 지정하지 않으면 전략군과 가장 잘 맞는 값을 고른다.
    # (화학적으로 해석 가능한 분류를 기준으로 삼는다는 뜻이며,
    #  특정 경로를 유리하게 만들기 위한 조정이 아니다.)
    threshold_source = "command_line"
    threshold = args.threshold
    if args.threshold is None:
        best = max(stability, key=lambda s: (s["strategy_agreement_fraction"],
                                             -abs(s["cluster_count"] - len(strat["clusters"]))))
        threshold = best["threshold"]
        threshold_source = "auto_max_strategy_agreement"

    labels = fcluster(Z, t=threshold, criterion="distance")
    k = int(labels.max())

    clusters = []
    for cid in range(1, k + 1):
        members = [ids[i] for i in range(n) if labels[i] == cid]
        sc = Counter(strat_of.get(m) for m in members)
        # 군집 내부 평균 유사도
        idx = [i for i in range(n) if labels[i] == cid]
        pairs = [simarr[i][j] for a_, i in enumerate(idx) for j in idx[a_ + 1:]]
        clusters.append(OrderedDict([
            ("cluster_id", "H%02d" % cid),
            ("route_count", len(members)),
            ("route_ids", members),
            ("mean_internal_similarity",
             round(float(sum(pairs) / len(pairs)), 4) if pairs else None),
            ("strategy_cluster_composition",
             OrderedDict((str(a), b) for a, b in sc.most_common())),
            ("dominant_strategy", strat_name.get(sc.most_common(1)[0][0])
             if sc else None),
        ]))

    agree_frac = pair_agreement(labels)

    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["route_count"] = n
    doc["clustering_performed"] = True
    doc["distance_metric"] = "1 - 가중 평균 유사도"
    doc["linkage_method"] = method
    doc["threshold"] = threshold
    doc["threshold_source"] = threshold_source
    doc["cluster_count"] = k
    doc["similarity_components"] = [
        OrderedDict([("name", nm), ("weight", w), ("reflects", desc),
                     ("undetermined_pair_count", comp_missing.get(nm, 0))])
        for nm, w, desc in COMPONENTS]
    doc["minimum_effective_weight"] = round(eff_weight_min, 4)
    doc["threshold_stability"] = stability
    doc["strategy_cluster_agreement_fraction"] = round(agree_frac, 4) if agree_frac is not None else None
    doc["clusters"] = clusters
    doc["notice"] = ("목표 분자는 모든 경로에서 같으므로 목표 분자 유사도는 쓰지 "
                     "않았다. 임계값 하나에서 얻은 군집을 절대적인 전략 분류로 "
                     "보지 않는다.")
    R.write_json(os.path.join(out, "route_clusters.json"), doc)

    # 유사도 행렬 CSV
    rows = []
    for i in range(n):
        row = OrderedDict([("route_id", ids[i])])
        for j in range(n):
            row[ids[j]] = "" if sim[i][j] is None else round(sim[i][j], 4)
        rows.append(row)
    R.write_csv(os.path.join(out, "route_similarity_matrix.csv"), rows,
                ["route_id"] + ids)

    compdir = os.path.join(out, "similarity_components")
    os.makedirs(compdir, exist_ok=True)
    for name, _, _ in COMPONENTS:
        crows = []
        for i in range(n):
            row = OrderedDict([("route_id", ids[i])])
            for j in range(n):
                v = comp[name][i][j]
                row[ids[j]] = "" if v is None else round(v, 4)
            crows.append(row)
        R.write_csv(os.path.join(compdir, "%s.csv" % name), crows,
                    ["route_id"] + ids)

    crows = []
    for c in clusters:
        crows.append(OrderedDict([
            ("cluster_id", c["cluster_id"]),
            ("route_count", c["route_count"]),
            ("mean_internal_similarity", c["mean_internal_similarity"]),
            ("dominant_strategy", c["dominant_strategy"]),
            ("route_ids", ";".join(c["route_ids"])),
        ]))
    R.write_csv(os.path.join(out, "cluster_summary.csv"), crows)

    # 방법론 문서
    lines = ["# 경로 유사도 및 군집 분석 방법", "",
             "생성 시각: %s" % doc["generated_at"], "",
             "## 유사도 구성 요소", "",
             "| 구성 요소 | 가중치 | 무엇을 반영하는가 | 판정 불가 쌍 |",
             "|---|---:|---|---:|"]
    for nm, w, desc in COMPONENTS:
        lines.append("| `%s` | %.2f | %s | %d |"
                     % (nm, w, desc, comp_missing.get(nm, 0)))
    lines += ["", "합성 유사도는 계산 가능한 구성 요소만 쓰고 유효 가중치의 합으로 "
              "다시 나눈다. 이번 분석에서 쓰인 최소 유효 가중치는 %.2f 이다."
              % eff_weight_min, "",
              "목표 분자는 모든 경로에서 동일하므로 목표 분자 fingerprint 유사도는 "
              "경로를 구분하지 못한다. 따라서 쓰지 않았다.", "",
              "## 거리 함수와 연결 방법", "",
              "- 거리: `1 - 가중 평균 유사도`",
              "- 연결 방법(linkage): `%s`" % method,
              "- 임계값: `%.2f` (%s)" % (threshold, threshold_source),
              "- 군집 수: %d" % k, "",
              "## 임계값에 따른 군집 수 변화", "",
              "| 임계값 | 군집 수 | 전략군 일치도 | 군집 크기 |",
              "|---:|---:|---:|---|"]
    for st in stability:
        lines.append("| %.2f | %d | %.3f | %s |"
                     % (st["threshold"], st["cluster_count"],
                        st["strategy_agreement_fraction"],
                        ", ".join(map(str, st["cluster_sizes"][:10]))))
    lines += ["", "임계값을 바꾸면 군집 수가 달라진다. 한 임계값의 결과를 절대적인 "
              "합성 전략 분류로 보지 않는다. 화학적 해석은 "
              "`strategy_clusters.json` 의 반응 유형 기반 분류를 기준으로 한다.", "",
              "## 전략군과의 일치도", "",
              "두 경로가 같은 군집에 속하는지 여부가 전략군 분류와 일치하는 비율: "
              "**%.1f%%**" % (100.0 * doc["strategy_cluster_agreement_fraction"]),
              ""]
    with open(os.path.join(out, "clustering_methodology.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("유사도 행렬 %dx%d 계산. 계층 군집 %d개 (임계값 %.2f, linkage=%s)."
          % (n, n, k, threshold, method))
    print("전략군과의 쌍 일치도: %.1f%%"
          % (100.0 * doc["strategy_cluster_agreement_fraction"]))
    print("임계값별 군집 수: %s"
          % ", ".join("%.2f→%d" % (s["threshold"], s["cluster_count"])
                      for s in stability[::3]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
