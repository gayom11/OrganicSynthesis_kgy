# -*- coding: utf-8 -*-
"""Phase 3 조건 예측 결과를 그림으로 낸다 (Phase 3 §16).

Phase 2 그림은 건드리지 않는다. 유효한 데이터가 없는 그림은 만들지 않고
그 사실을 figure_manifest.json 에 남긴다.
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

import routelib as R

TEAL, NAVY, GRAY = "#006D70", "#162B48", "#47596B"
PURPLE, RED, AMBER = "#644D99", "#B3261E", "#8A6100"
SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")

NAMES = {
    "CN(C)C=O": "DMF", "CS(C)=O": "DMSO", "CN1CCCC1=O": "NMP",
    "CO": "MeOH", "CCO": "EtOH", "O": "H2O", "Cc1ccccc1": "톨루엔",
    "c1ccncc1": "피리딘", "C1CCOC1": "THF", "CC#N": "MeCN",
    "C1COCCOCCOCCOCCOCCO1": "18-crown-6",
    "[K+].[OH-]": "KOH", "[Na+].[OH-]": "NaOH",
    "O=C([O-])[O-].[K+].[K+]": "K2CO3",
    "O=C([O-])[O-].[Na+].[Na+]": "Na2CO3",
    "O=C([O-])[O-].[Cs+].[Cs+]": "Cs2CO3",
    "CC(C)(C)[O-].[K+]": "KOtBu", "CC(C)(C)[O-].[Na+]": "NaOtBu",
    "[H-].[Na+]": "NaH", "Cl": "HCl", "CC(=O)O": "AcOH",
    "O=S(=O)(O)O": "H2SO4", "[Cu]": "Cu", "[Cu]I": "CuI", "[Cu]Br": "CuBr",
    "[Pd]": "Pd", "O=C(O)[C@@H]1CCCN1": "L-프롤린", "N": "NH3",
    "CCN(CC)CC": "Et3N", "[BH4-].[Na+]": "NaBH4",
    "Br": "HBr", "I": "HI", "CCCCO": "n-뷰탄올", "CC(C)O": "아이소프로판올",
    "CC(=O)N(C)C": "DMA", "O=S(Cl)Cl": "SOCl2", "ClP(Cl)(Cl)=O": "POCl3",
}


def short(smiles, limit=18):
    if not smiles:
        return "(없음)"
    n = NAMES.get(smiles)
    if n:
        return n
    return smiles if len(smiles) <= limit else smiles[:limit - 1] + "…"


def setup_font():
    for name in ("Malgun Gothic", "NanumGothic", "Noto Sans CJK KR"):
        try:
            font_manager.findfont(name, fallback_to_default=False)
            plt.rcParams["font.family"] = name
            break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 160
    plt.rcParams["savefig.dpi"] = 160
    plt.rcParams["font.size"] = 11


def save(fig, path, manifest, title, data_sources, priority, note=None):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    manifest.append(OrderedDict([
        ("file", os.path.basename(path)), ("title", title),
        ("data_sources", data_sources), ("report_priority", priority),
        ("note", note)]))
    print("  %s" % os.path.basename(path))


def barh(ax, labels, values, color, xlabel):
    y = range(len(labels))
    ax.barh(list(y), values, color=color)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    for i, v in enumerate(values):
        ax.text(v + max(values) * 0.01, i, str(v), va="center", fontsize=9)
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 3 그림 생성")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)
    setup_font()

    base = args.output_dir
    figs = os.path.join(base, "figures")
    os.makedirs(figs, exist_ok=True)
    P = R.read_json(os.path.join(base, "predictions",
                                 "condition_predictions.json"))
    D = R.read_json(os.path.join(base, "analysis",
                                 "condition_distribution.json"))
    V = R.read_json(os.path.join(base, "analysis",
                                 "chemical_plausibility_review.json"))
    C = R.read_json(os.path.join(base, "analysis",
                                 "route_condition_coverage.json"))
    REP = R.read_json(os.path.join(base, "analysis",
                                   "representative_route_conditions.json"))
    MAN = R.read_json(os.path.join(base, "manifests",
                                   "inference_manifest_full.json"))
    rx = P["reactions"]
    n = len(rx)
    manifest, skipped = [], []
    print("그림 생성:")

    # 1. 처리 현황
    sc = P["status_counts"]
    fig, ax = plt.subplots(figsize=(7, 4))
    ks = list(sc.keys())
    vs = [sc[k] for k in ks]
    ax.bar(ks, vs, color=[TEAL if k in ("predicted", "reused") else RED
                          for k in ks])
    for i, v in enumerate(vs):
        ax.text(i, v, " %d" % v, ha="center", va="bottom", fontsize=10)
    ax.set_ylabel("반응 수 (종)")
    ax.set_title("조건 예측 처리 현황 (고유 반응 %d종 기준)" % n)
    ax.set_ylim(0, max(vs) * 1.15)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(figs, "p3_fig01_status.png"), manifest,
         "조건 예측 처리 현황", ["predictions/condition_predictions.json"],
         "high", "분모 = 전체 고유 반응 %d종" % n)

    # 2. 반응 유형별 커버리지와 표본 수
    tr = D["reaction_type_rows"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    labels = ["%s\n(n=%d)" % (t["reaction_type"], t["reaction_count"])
              for t in tr]
    rates = [t["coverage_rate"] * 100 for t in tr]
    cols = [AMBER if t["small_sample"] else TEAL for t in tr]
    ax.bar(labels, rates, color=cols)
    for i, t in enumerate(tr):
        ax.text(i, rates[i], " %d/%d" % (t["coverage_numerator"],
                                         t["coverage_denominator"]),
                ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("조건 확보 비율 (%)")
    ax.set_ylim(0, 115)
    ax.set_title("반응 유형별 조건 확보 비율과 표본 수\n"
                 "(주황 = 표본 10종 미만, 해석 제한)")
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(figs, "p3_fig02_type_coverage.png"), manifest,
         "반응 유형별 조건 확보 비율", ["analysis/reaction_type_summary.csv"],
         "high", "막대 위 숫자는 분자/분모")

    # 3~5. Top-1 성분 빈도
    for key, slot, color, label in (
            ("p3_fig03_top1_catalyst.png", "catalyst1", PURPLE, "촉매"),
            ("p3_fig04_top1_solvent.png", "solvent1", TEAL, "용매"),
            ("p3_fig05_top1_reagent.png", "reagent1", NAVY, "시약")):
        cnt = Counter()
        for r in rx:
            if r["top1_components"]:
                cnt[r["top1_components"].get(slot) or None] += 1
        if not cnt:
            skipped.append({"figure": key, "reason": "유효 데이터 없음"})
            continue
        items = cnt.most_common(12)
        fig, ax = plt.subplots(figsize=(8, max(3.2, 0.42 * len(items) + 1.6)))
        barh(ax, [short(k) for k, _ in items], [v for _, v in items], color,
             "Top-1 조건에 등장한 반응 수 (종)")
        ax.set_title("Top-1 조건의 %s 후보 출현 빈도 (반응 %d종 기준)\n"
                     "추천 경향이며 최적 조건이라는 뜻이 아니다" % (label, n))
        save(fig, os.path.join(figs, key), manifest,
             "Top-1 %s 후보 출현 빈도" % label,
             ["predictions/condition_predictions.json"], "high",
             "'(없음)' 은 모델이 그 슬롯에 성분을 내놓지 않은 경우")

    # 6. 반응 유형별 Top-1 용매 분포 (누적)
    types = [t["reaction_type"] for t in tr]
    sol_by = {t: Counter() for t in types}
    for r in rx:
        if r["top1_components"]:
            sol_by[r["reaction_type"]][
                r["top1_components"].get("solvent1") or None] += 1
    topsol = [k for k, _ in Counter(
        {k: sum(c[k] for c in sol_by.values())
         for k in {k for c in sol_by.values() for k in c}}).most_common(6)]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    bottom = [0] * len(types)
    palette = [TEAL, NAVY, PURPLE, AMBER, GRAY, RED]
    for j, s in enumerate(topsol):
        vals = [sol_by[t][s] for t in types]
        ax.bar(types, vals, bottom=bottom, label=short(s),
               color=palette[j % len(palette)])
        bottom = [b + v for b, v in zip(bottom, vals)]
    other = [tr[i]["reaction_count"] - bottom[i] for i in range(len(types))]
    if any(other):
        ax.bar(types, other, bottom=bottom, label="그 밖", color="#C9D1D9")
    ax.set_ylabel("반응 수 (종)")
    ax.set_title("반응 유형별 Top-1 용매 분포 (반응 %d종)" % n)
    ax.legend(fontsize=8, ncol=3, loc="upper right")
    ax.tick_params(axis="x", labelrotation=12)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(figs, "p3_fig06_type_solvent.png"), manifest,
         "반응 유형별 Top-1 용매 분포",
         ["predictions/condition_predictions.json"], "medium")

    # 7. Top-k 점수 분포
    byrank = {}
    for r in rx:
        for c in r["predicted_conditions"]:
            if c["model_score"] is not None:
                byrank.setdefault(c["rank"], []).append(c["model_score"])
    ranks = sorted(byrank)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.boxplot([byrank[k] for k in ranks], tick_labels=[str(k) for k in ranks],
               patch_artist=True,
               boxprops=dict(facecolor="#CFE8E8", color=NAVY),
               medianprops=dict(color=RED))
    ax.set_xlabel("조건 순위 (top-k)")
    ax.set_ylabel("모델 점수 (빔 서치 순위 점수)")
    ax.set_title("순위별 모델 점수 분포 (반응 %d종 × 후보 %d개 = %d개)\n"
                 "점수는 확률도 수율도 아니다"
                 % (n, len(ranks), D["total_condition_candidates"]))
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(figs, "p3_fig07_score_distribution.png"),
         manifest, "순위별 모델 점수 분포",
         ["predictions/condition_predictions.json"], "high",
         "점수 정의: 빔 서치 순위 점수")

    # 8. 단계 수별 조건 커버리지
    cbs = C["coverage_by_step_count"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ks = sorted(cbs, key=int)
    vals = [cbs[k]["mean_coverage"] * 100 for k in ks]
    ax.bar(ks, vals, color=TEAL)
    for i, k in enumerate(ks):
        ax.text(i, vals[i], " 경로 %d개" % cbs[k]["route_count"],
                ha="center", va="bottom", fontsize=9)
    ax.set_xlabel("합성경로 단계 수")
    ax.set_ylabel("평균 조건 커버리지 (%)")
    ax.set_ylim(0, 118)
    ax.set_title("합성경로 단계 수별 조건 커버리지 (경로 %d개)\n"
                 "커버리지 100%%가 실험적 실행 가능성을 뜻하지 않는다"
                 % C["route_count"])
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(figs, "p3_fig08_coverage_by_steps.png"), manifest,
         "단계 수별 조건 커버리지",
         ["analysis/route_condition_coverage.json"], "medium")

    # 9. 대표 경로 조건
    steps = REP.get("steps") or []
    if steps:
        fig, axes = plt.subplots(len(steps), 1,
                                 figsize=(9, 3.4 * len(steps)), squeeze=False)
        for i, st in enumerate(steps):
            ax = axes[i][0]
            cs = st["predicted_conditions"][:5]
            labs = ["top-%d" % c["rank"] for c in cs]
            scs = [c["model_score"] for c in cs]
            ax.barh(range(len(cs)), scs, color=TEAL)
            ax.set_yticks(range(len(cs)))
            ax.set_yticklabels(labs)
            ax.invert_yaxis()
            ax.set_xlabel("모델 점수 (빔 서치 순위 점수)")
            # 점수가 음수라 막대는 0 에서 왼쪽으로 뻗는다. 조건 문구는 0 의
            # 오른쪽 빈 영역에 두고, 그만큼 x 범위를 넓혀 잘리지 않게 한다.
            lo = min(scs)
            ax.set_xlim(lo * 1.06, abs(lo) * 1.35)
            for j, c in enumerate(cs):
                txt = ", ".join("%s=%s" % (k[:3], short(v, 16))
                                for k, v in c["components"].items() if v)
                ax.text(abs(lo) * 0.03, j,
                        txt or "(모든 슬롯이 비어 있음)",
                        va="center", fontsize=8.5, color=NAVY)
            ax.axvline(0, color=GRAY, lw=0.8)
            ax.set_title("%s 단계 %d (%s) — %s"
                         % (REP["route_id"], st["step_index"],
                            st["reaction_id"], st["reaction_type_candidate"]),
                         fontsize=10.5)
            ax.grid(axis="x", alpha=0.3)
            ax.set_axisbelow(True)
        fig.suptitle("대표 경로 %s 의 Parrot 예측 조건 (상위 5개)"
                     % REP["route_id"], y=1.0)
        save(fig, os.path.join(figs, "p3_fig09_representative_route.png"),
             manifest, "대표 경로 조건 예측 결과",
             ["analysis/representative_route_conditions.json"], "high",
             "조건은 전부 Parrot 실제 출력")
    else:
        skipped.append({"figure": "p3_fig09_representative_route.png",
                        "reason": "대표 경로 단계 정보 없음"})

    # 10. 타당성 검토 / 검토 항목 분포
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.4))
    vc = V["verdict_counts"]
    a1.bar(list(vc.keys()), list(vc.values()),
           color=[TEAL if k == "not_contradicted" else AMBER
                  if k == "requires_review" else RED for k in vc])
    for i, (k, v) in enumerate(vc.items()):
        a1.text(i, v, " %d" % v, ha="center", va="bottom", fontsize=10)
    a1.set_ylabel("반응 수 (종)")
    a1.set_title("화학적 타당성 판정 (반응 %d종)" % n)
    a1.tick_params(axis="x", labelrotation=10)
    a1.grid(axis="y", alpha=0.3)
    a1.set_axisbelow(True)
    ac = list(V["aspect_counts"].items())
    barh(a2, [k for k, _ in ac], [v for _, v in ac], PURPLE, "발생 건수")
    a2.set_title("검토 항목별 발생 건수")
    save(fig, os.path.join(figs, "p3_fig10_plausibility.png"), manifest,
         "화학적 타당성 검토 및 검토 항목 분포",
         ["analysis/chemical_plausibility_review.json"], "high",
         "not_contradicted 는 규칙 검사에서 모순을 찾지 못했다는 뜻")

    # 11. Phase 2 순위와 검토 필요 단계 수
    pts = [(r["phase2_rank"], r["steps_requiring_review"], r["step_count"])
           for r in C["routes"] if r["phase2_rank"] is not None]
    covs = {r["condition_coverage"] for r in C["routes"]}
    if pts:
        fig, ax = plt.subplots(figsize=(8.5, 4.6))
        sc_ = ax.scatter([p[0] for p in pts], [p[1] for p in pts],
                         c=[p[2] for p in pts], cmap="viridis", s=22,
                         alpha=0.85)
        plt.colorbar(sc_, ax=ax, label="경로 단계 수")
        ax.set_xlabel("Phase 2 종합 순위 (1 = 상위)")
        ax.set_ylabel("추가 검토가 필요한 단계 수")
        note = ("조건 커버리지는 경로 %d개 전부 %s 로 일정해 변별력이 없어, "
                "검토 필요 단계 수를 대신 쓴다"
                % (C["route_count"], sorted(covs)[0]
                   if len(covs) == 1 else "가변"))
        ax.set_title("Phase 2 경로 순위와 조건 검토 부담\n%s" % note,
                     fontsize=10.5)
        ax.grid(alpha=0.3)
        ax.set_axisbelow(True)
        save(fig, os.path.join(figs, "p3_fig11_rank_vs_review.png"),
             manifest, "Phase 2 순위와 조건 검토 부담의 관계",
             ["analysis/route_condition_coverage.json",
              "route_analysis/route_ranking.csv"], "medium", note)
    else:
        skipped.append({"figure": "p3_fig11_rank_vs_review.png",
                        "reason": "Phase 2 순위를 찾지 못했다"})

    # 12. 묶음 실행 효율
    ch = [c for c in MAN["chunks"] if c.get("status") == "done"]
    if ch:
        fig, ax = plt.subplots(figsize=(8.5, 4.2))
        ids = [c["chunk_id"] for c in ch]
        per = [c["elapsed_seconds"] / c["input_count"] for c in ch]
        ax.bar([str(i) for i in ids], per, color=NAVY)
        ax.axhline(MAN["seconds_per_model_input"], color=RED, ls="--",
                   label="평균 %.3f초" % MAN["seconds_per_model_input"])
        ax.set_xlabel("묶음 번호 (묶음당 최대 %d개 입력)"
                      % MAN["inference_config"]["chunk_size"])
        ax.set_ylabel("모델 입력당 실행 시간 (초)")
        ax.set_title("묶음별 추론 효율 — 모델 입력 %d개, 누적 %.1f초 (CPU)"
                     % (MAN["unique_model_input_count"],
                        MAN.get("cumulative_elapsed_seconds")
                        or MAN["actual_elapsed_seconds_this_run"]))
        ax.legend(fontsize=9)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        save(fig, os.path.join(figs, "p3_fig12_batch_efficiency.png"),
             manifest, "묶음 실행 효율",
             ["manifests/inference_manifest_full.json"], "medium")

    # 온도 그림: 모델이 온도를 내놓지 않으므로 만들지 않는다
    skipped.append(OrderedDict([
        ("figure", "p3_fig_temperature.png"),
        ("reason", "이 체크포인트는 온도를 예측하지 않는다 "
                   "(config dataset_args.use_temperature = false). "
                   "유효 데이터가 없어 그림을 만들지 않았다.")]))

    out = OrderedDict()
    out["generated_at"] = R.utc_now()
    out["figure_count"] = len(manifest)
    out["figures"] = manifest
    out["skipped_figures"] = skipped
    out["report_priority_high"] = [m["file"] for m in manifest
                                   if m["report_priority"] == "high"]
    out["report_note"] = ("최종 보고서는 최대 20페이지이므로 모든 그림을 "
                          "넣지 않는다. report_priority 가 high 인 그림을 "
                          "우선 후보로 둔다.")
    R.write_json(os.path.join(base, "manifests", "figure_manifest.json"), out)
    print("그림 %d장, 만들지 않은 그림 %d장" % (len(manifest), len(skipped)))
    print("우선 후보: %s" % ", ".join(out["report_priority_high"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
