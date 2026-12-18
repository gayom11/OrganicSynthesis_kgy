"""Solar Pro4 가 보고서를 쓸 때 쓸 근거·표·그림·구성 계획을 만든다.

보고서 본문은 쓰지 않는다. 다른 모델이 미리 써 둔 본문도 넣지 않는다.
이미 있는 그림 중 쓸 만한 것은 다시 만들지 않고 그대로 쓴다.
실제 자료가 없는 그림은 목록에서 뺀다.
"""

import argparse
import csv
import io
import json
import os
import sys

# 어느 물질의 결과를 다룰지는 --results-dir 로 받는다.
# 기본값은 이 저장소가 분석한 물질이며, 다른 물질을 분석할 때는
# 반드시 그 물질의 폴더를 준다. 한 물질의 결과를 다른 물질의
# 결과로 쓰지 않기 위해서다.
DEFAULT_RESULTS_REL = "results/vortioxetine_full"
V_REL = DEFAULT_RESULTS_REL  # --results-dir 로 덮어쓴다

# 그림 설명과 한계 문구는 이 물질의 결과를 보고 쓴 글이다. 다른 물질에
# 그대로 쓰면 틀린 설명이 된다. 어느 물질을 보고 쓴 것인지 기록해 두어
# 다른 물질을 분석할 때 알아차릴 수 있게 한다.
CAPTIONS_WRITTEN_FOR = DEFAULT_RESULTS_REL


def caption_warning():
    """캡션을 쓴 물질과 지금 분석하는 물질이 다르면 경고를 만든다."""
    if V_REL == CAPTIONS_WRITTEN_FOR:
        return None
    return ("그림 설명과 한계 문구는 %s 의 결과를 보고 쓴 글이다. "
            "지금 분석하는 %s 에는 맞지 않을 수 있다. "
            "본문을 쓰기 전에 설명을 다시 확인한다."
            % (CAPTIONS_WRITTEN_FOR, V_REL))


def load(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_csv(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def exists(root, rel):
    full = os.path.join(root, rel.replace("/", os.sep))
    return os.path.isfile(full) and os.path.getsize(full) > 0


# ---------------------------------------------------------------
# 보고서용 그림 — §33 의 여덟 자리
# ---------------------------------------------------------------
def figure_plan(root):
    """자리마다 이미 있는 그림을 먼저 찾는다. 없는 자리만 새로 만든다."""
    P = V_REL
    plan = [
        {
            "figure_id": "F1",
            "title": "전체 파이프라인과 모델별 실행 결과",
            "actual_tool": "matplotlib (작도). 내용은 Phase 1~9 실행 기록.",
            "data_source": [P + "/integrated_analysis/"
                                "model_execution_manifest.json"],
            "image_path": P + "/integrated_analysis/figures/"
                              "F1_pipeline_overview.png",
            "source_phase": 10,
            "reuse": False,
            "caption_guidance": "Phase 1~9 에서 쓴 모델 10종과 각 단계의 "
                                "실행 성공 여부, 유효 결과 확보 여부를 함께 "
                                "보여 준다. 실행 성공과 유효 결과 확보는 "
                                "다른 것이다.",
            "report_priority": "high",
            "interpretation_limits": [
                "실행 성공이 예측의 정확성을 뜻하지 않는다.",
                "어떤 모델도 실험으로 검증되지 않았다.",
            ],
        },
        {
            "figure_id": "F2",
            "title": "대표 경로와 비교 경로의 2D 구조",
            "actual_tool": "RDKit",
            "data_source": [P + "/route_analysis/normalized_routes.json"],
            "image_path": P + "/route_analysis/figures/"
                              "fig17_representative_route_comparison.png",
            "alternatives": [P + "/route_analysis/figures/fig14_primary_route.png",
                             P + "/route_analysis/figures/"
                                 "fig15_alternative_route.png"],
            "source_phase": 2,
            "reuse": True,
            "caption_guidance": "AiZynthFinder 가 내놓은 대표 경로 R004 와 "
                                "비교 경로의 구조식이다. AI 예측 경로이며 "
                                "실험으로 확인한 합성 경로가 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "AI 역합성 예측이다. 실험으로 확인하지 않았다.",
                "경로 순위는 Phase 2 의 MCDA 결과 그대로이며 "
                "이후 단계 결과를 점수로 더하지 않았다.",
            ],
        },
        {
            "figure_id": "F3",
            "title": "AiZynthFinder 경로 분석 — 길이, 전략, 반응 분류",
            "actual_tool": "AiZynthFinder 출력 + matplotlib",
            "data_source": [P + "/route_analysis/phase2_summary.json"],
            "image_path": P + "/route_analysis/figures/"
                              "fig06_reaction_class_distribution.png",
            "alternatives": [P + "/route_analysis/figures/"
                                 "fig04_route_length_distribution.png",
                             P + "/route_analysis/figures/fig13_pareto_front.png",
                             P + "/route_analysis/figures/"
                                 "fig03_route_filtering_summary.png"],
            "source_phase": 2,
            "reuse": True,
            "caption_guidance": "경로 359개와 고유 반응 357개의 분포다. "
                                "359 는 경로 수이고 357 은 반응 수다. "
                                "두 숫자를 섞어 쓰지 않는다.",
            "report_priority": "high",
            "interpretation_limits": [
                "경로 수와 반응 수는 다른 값이다.",
                "모델 점수를 합성 성공 확률로 읽지 않는다.",
            ],
        },
        {
            "figure_id": "F4",
            "title": "조건 예측 검토와 수율 모델 적용 범위 판정",
            "actual_tool": "Parrot 출력 + ReactionT5v2-yield 출력 + matplotlib",
            "data_source": [P + "/condition_prediction/phase3_summary.json",
                            P + "/yield_prediction/phase4_summary.json"],
            "image_path": P + "/condition_prediction/figures/"
                              "p3_fig10_plausibility.png",
            "alternatives": [P + "/yield_prediction/figures/"
                                 "p4_fig01_r2_by_eval_set.png",
                             P + "/yield_prediction/figures/"
                                 "p4_fig04_negative_controls.png"],
            "source_phase": 3,
            "reuse": True,
            "caption_guidance": "조건 후보 5,355개 중 모순이 발견되지 않은 "
                                "73건과 검토가 필요한 284건을 보여 준다. "
                                "'모순 없음'은 '맞다'가 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "AI 제안 조건이며 실험 조건이 아니다.",
                "문헌으로 확인된 조건은 0건이다.",
                "수율 모델은 적용 범위 밖으로 판정됐고 채택된 수율은 없다.",
            ],
        },
        {
            "figure_id": "F5",
            "title": "AI 예측과 문헌 실험 결과의 비교",
            "actual_tool": "문헌 조사 결과 + RDKit 구조 비교 + matplotlib",
            "data_source": [P + "/literature_validation/analysis/"
                                "reaction_literature_match.json"],
            "image_path": P + "/literature_validation/figures/"
                              "p5_fig03_three_values.png",
            "alternatives": [P + "/literature_validation/figures/"
                                 "p5_fig01_match_level.png"],
            "source_phase": 5,
            "reuse": True,
            "caption_guidance": "AI 원시 출력, 채택 수율(없음), 문헌 실험 "
                                "수율을 서로 다른 종류의 값으로 나란히 둔다. "
                                "하나의 수치로 합치지 않는다.",
            "report_priority": "high",
            "interpretation_limits": [
                "AI 예측 수율과 문헌 실험 수율은 다른 종류의 값이다.",
                "Level A 정확 일치는 X019 한 건뿐이다.",
                "문헌 수율 50% 는 4-클로로벤조산염 기준 분리 수율이며 "
                "유리 염기 기준이 아니다.",
                "이 과제에서 실험으로 재현하지 않았다.",
            ],
        },
        {
            "figure_id": "F6",
            "title": "MOPAC PM7 전자 구조 — 궤도 에너지와 반응 부위 전하",
            "actual_tool": "MOPAC 23.2.6 (PM7) + matplotlib",
            "data_source": [P + "/quantum_chemistry/analysis/"
                                "quantum_properties.csv",
                            P + "/quantum_chemistry/analysis/"
                                "reaction_site_charge_analysis.csv"],
            "image_path": P + "/quantum_chemistry/figures/"
                              "fig3_reaction_site_charges.png",
            "alternatives": [P + "/quantum_chemistry/figures/"
                                 "fig2_orbital_diagram.png",
                             P + "/quantum_chemistry/figures/"
                                 "fig4_orbital_atom_contribution.png"],
            "source_phase": 7,
            "reuse": True,
            "caption_guidance": "PM7 로 구한 HOMO/LUMO 와 반응 부위 원자의 "
                                "부분 전하다. 반준경험적 계산값이며 "
                                "활성화 에너지가 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "PM7 반준경험적 계산값이다.",
                "전이 상태와 활성화 에너지를 계산하지 않았다.",
                "전하 값으로 반응 속도나 수율을 말하지 않는다.",
            ],
        },
        {
            "figure_id": "F7",
            "title": "EPI Suite 추정 물성 — 끓는점과 녹는점",
            "actual_tool": "US EPA EPI Suite v4.11 (MPBPWIN) + matplotlib",
            "data_source": [P + "/physicochemical_properties/"
                                "property_registry.json"],
            "image_path": P + "/physicochemical_properties/figures/"
                              "fig1_bp_mp_comparison.png",
            "alternatives": [P + "/physicochemical_properties/figures/"
                                 "fig2_prediction_error.png"],
            "source_phase": 8,
            "reuse": True,
            "caption_guidance": "분자 11종의 끓는점·녹는점 추정값이다. "
                                "추정값이며 측정값이 아니다. "
                                "유리 염기 기준이고 브로민화수소산염이 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "EPI Suite 추정값이며 측정값이 아니다.",
                "끓는점은 760 mmHg 기준 추정이며 실제 증류 온도가 아니다.",
                "녹는점은 방법 간 차이가 크다 (M03 은 198 °C 범위).",
                "유리 염기 기준이며 염 형태의 실험값과 직접 비교하지 않는다.",
            ],
        },
        {
            "figure_id": "F8",
            "title": "반응 부위의 3D 입체 환경",
            "actual_tool": "BIOVIA Discovery Studio Visualizer (수치 계산) "
                           "+ matplotlib (작도)",
            "data_source": [P + "/structure_visualization/"
                                "reaction_site_accessibility.csv"],
            "image_path": P + "/structure_visualization/figures/"
                              "fig1_reaction_site_accessibility.png",
            "source_phase": 9,
            "reuse": True,
            "caption_guidance": "Discovery Studio 가 MOPAC 최적화 좌표에서 "
                                "직접 읽은 원자 사이 거리와 분자 표면적이다. "
                                "정성적 비교이며 반응성 예측이 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "입체 환경의 정성적 비교다.",
                "표면 노출이 많다고 반응이 잘 되는 것이 아니다.",
                "접근성이 높다고 수율이 높은 것이 아니다.",
                "거리가 짧다고 활성화 에너지가 낮은 것이 아니다.",
            ],
        },
        {
            "figure_id": "F9",
            "title": "Discovery Studio 로 본 3D 구조",
            "actual_tool": "BIOVIA Discovery Studio Visualizer 2025 Client "
                           "v25.1.0 (화면 캡처) + matplotlib (배치)",
            "data_source": [P + "/structure_visualization/"
                                "visualization_manifest.json",
                            P + "/structure_visualization/screenshots/"],
            "image_path": P + "/structure_visualization/figures/"
                              "fig3_dsv_3d_structures.png",
            "source_phase": 9,
            "reuse": False,
            "caption_guidance": "Discovery Studio Visualizer 가 Phase 7 MOPAC "
                                "PM7 최적화 좌표로 그린 3D 구조다. "
                                "공-막대 모형이며 구조를 다시 최적화하지 "
                                "않았다. 사용자가 클라이언트 화면을 직접 "
                                "캡처한 것이고 SaveImage 출력이 아니다.",
            "report_priority": "high",
            "interpretation_limits": [
                "구조를 보여 줄 뿐이며 반응성이나 수율의 근거가 아니다.",
                "원자 이름표는 붙이지 않았다. 반응 자리 수치는 표에 있다.",
                "유리 염기 구조이며 염 형태가 아니다.",
                "기체상 계산 구조이며 용매 안의 구조가 아니다.",
                "전역 최저 에너지 구조라고 단정하지 않는다.",
            ],
        },
    ]
    excluded = [{
        "figure_id": "P9-F3-labels",
        "title": "반응 자리 원자 이름표를 붙인 3D 화면 이미지",
        "reason": "3D 구조 이미지는 F9 로 확보했으나 원자 이름표는 붙이지 "
                  "않았다. 이름표 없는 그림을 이름표가 있는 것처럼 쓰지 "
                  "않는다. 반응 자리 수치는 표 T5 에 있다.",
        "status": "not_applicable",
        "note": "SaveImage 는 형식 인자 8가지로 모두 실패했다(0바이트). "
                "원인은 밝히지 못했다. 사용자가 화면을 직접 캡처해 "
                "이미지를 확보했으므로 보고서에는 지장이 없다.",
    }]
    for f in plan:
        f["image_exists"] = exists(root, f["image_path"])
        f["alternatives_exist"] = [a for a in f.get("alternatives", [])
                                   if exists(root, a)]
    return plan, excluded


# ---------------------------------------------------------------
# F1 그림 — 유일하게 새로 만드는 것
# ---------------------------------------------------------------
def draw_pipeline(root, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, Rectangle
    from matplotlib import font_manager

    for name in ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim"):
        if any(f.name == name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False

    man = load(os.path.join(root, V_REL, "integrated_analysis",
                            "model_execution_manifest.json"), {})
    models = man.get("models", [])
    stages = [
        (1, "환경 구축\n모델 검증"),
        (2, "역합성 경로\n탐색"),
        (3, "반응 조건\n예측"),
        (4, "수율 예측\n시도"),
        (5, "문헌·특허\n검증"),
        (6, "모델 간\n비교"),
        (7, "양자화학\n계산"),
        (8, "물성\n추정"),
        (9, "3D 구조\n분석"),
    ]
    verdicts = load(os.path.join(root, V_REL, "integrated_analysis",
                                 "integrated_results.json"),
                    {}).get("phase_verdicts", {})
    # 색은 각 단계가 실제로 기록한 판정을 따른다. 없는 판정을 지어내지 않는다.
    palette = {"GO": "#7fa8c9", "CONDITIONAL GO": "#e0b48a",
               "NO-GO": "#c47a7a", "not_recorded": "#cfcfcf"}

    fig, (ax, ax2) = plt.subplots(
        2, 1, figsize=(13.5, 8.2), gridspec_kw={"height_ratios": [1, 1.35]})
    fig.patch.set_facecolor("white")

    # 위: 단계 흐름
    ax.set_facecolor("white")
    ax.set_xlim(0, len(stages))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, (ph, label) in enumerate(stages):
        verdict = (verdicts.get(str(ph)) or {}).get(
            "objective_achievement", "not_recorded")
        color = palette.get(verdict, "#cfcfcf")
        ax.text(i + 0.5, 0.11,
                {"GO": "GO", "CONDITIONAL GO": "조건부 GO",
                 "NO-GO": "NO-GO"}.get(verdict, "판정 미기재"),
                ha="center", va="center", fontsize=7.8, color="#555555")
        ax.add_patch(Rectangle((i + 0.08, 0.3), 0.84, 0.46,
                               facecolor=color, edgecolor="#4a4a4a",
                               linewidth=0.9))
        ax.text(i + 0.5, 0.53, label, ha="center", va="center", fontsize=9.2)
        ax.text(i + 0.5, 0.23, "Phase %d" % ph, ha="center", va="center",
                fontsize=8.6, color="#333333")
        if i < len(stages) - 1:
            ax.add_patch(FancyArrowPatch(
                (i + 0.93, 0.53), (i + 1.06, 0.53),
                arrowstyle="-|>", mutation_scale=11, color="#666666",
                linewidth=1.0))
    ax.text(len(stages) / 2.0, 0.92,
            "Phase 1~9 실행 흐름 — 색은 각 단계가 기록한 목표 달성 판정이다",
            ha="center", va="center", fontsize=10.6)
    ax.text(len(stages) / 2.0, 0.83,
            "파란색 GO   ·   주황색 조건부 GO   ·   회색 판정을 따로 "
            "적지 않은 단계 (작업은 완료)",
            ha="center", va="center", fontsize=8.8, color="#444444")

    # 아래: 모델별 상태
    ax2.set_facecolor("white")
    names = [m["model"] for m in models]
    y = list(range(len(models)))[::-1]
    for yy, m in zip(y, models):
        for x, key, lab in ((0, "execution_success", "실행"),
                            (1, "valid_results_obtained", "유효 결과"),
                            (2, "experimentally_verified", "실험 검증")):
            v = m[key]
            if v is True:
                c, t = "#4f7fa8", "O"
            elif v is False:
                c, t = "#c4845a", "X"
            else:
                c, t = "#bdbdbd", "-"
            ax2.add_patch(Rectangle((x + 0.1, yy - 0.34), 0.8, 0.68,
                                    facecolor=c, edgecolor="white"))
            ax2.text(x + 0.5, yy, t, ha="center", va="center",
                     fontsize=9.6, color="white", fontweight="bold")
    ax2.set_xlim(0, 3)
    ax2.set_ylim(-0.6, len(models) - 0.4)
    ax2.set_yticks(y)
    ax2.set_yticklabels(names, fontsize=9.2)
    ax2.set_xticks([0.5, 1.5, 2.5])
    ax2.set_xticklabels(["프로그램 실행 성공", "쓸 수 있는 결과 확보",
                         "실험으로 검증"], fontsize=9.4)
    ax2.xaxis.set_ticks_position("top")
    for sp in ax2.spines.values():
        sp.set_visible(False)
    ax2.tick_params(length=0)
    ax2.text(1.5, -0.52,
             "O 그렇다   X 아니다   - 확인하지 않음 / 해당 없음.  "
             "세 칸은 서로 다른 것을 묻는다.",
             ha="center", va="center", fontsize=8.8, color="#444444")

    fig.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=200, facecolor="white")
    fig.savefig(out_png.replace(".png", ".svg"), facecolor="white")
    plt.close(fig)
    return out_png


# ---------------------------------------------------------------
# 표 목록
# ---------------------------------------------------------------
def table_plan():
    P = V_REL + "/integrated_analysis"
    return [
        {"table_id": "T1", "title": "모델별 실행 현황",
         "file": P + "/cross_model_comparison.csv",
         "report_priority": "high",
         "caption_guidance": "모델 10종의 공식 출처, 입력 형식, 실행 성공 "
                             "여부, 유효 결과 확보 여부, 한계를 적는다.",
         "interpretation_limits": ["실행 성공, 유효 결과 확보, 실험 검증은 "
                                   "서로 다른 것이다."]},
        {"table_id": "T2", "title": "핵심 반응 세 건의 통합 비교",
         "file": P + "/key_reaction_comparison.csv",
         "report_priority": "high",
         "caption_guidance": "X004(대표 경로), X009(모델 간 공통 반응), "
                             "X019(문헌 근거 확보)를 같은 항목으로 비교한다.",
         "interpretation_limits": [
             "빈 항목은 not_available / not_run / not_applicable 로 두었고 "
             "다른 반응의 값으로 채우지 않았다.",
             "채택된 AI 수율은 세 반응 모두 없다."]},
        {"table_id": "T3", "title": "분자별 계산·추정 물성",
         "file": P + "/molecule_properties_comparison.csv",
         "report_priority": "medium",
         "caption_guidance": "MOPAC 전자 구조, EPI Suite 추정 물성, "
                             "Discovery Studio 표면적을 분자별로 모았다.",
         "interpretation_limits": [
             "MOPAC 값은 계산값, EPI Suite 값은 추정값이다.",
             "물성 분석을 하지 않은 분자는 not_run 이다.",
             "모두 유리 염기 기준이며 염 형태가 아니다."]},
        {"table_id": "T4", "title": "문헌·특허 근거 목록",
         "file": V_REL + "/literature_validation/evidence/"
                         "literature_registry.csv",
         "report_priority": "high",
         "caption_guidance": "특허 9건과 논문 2건의 식별자, 출원인, 연도, "
                             "URL 이다. 식별자 11건의 실존을 모두 확인했다.",
         "interpretation_limits": ["원문 접근에 실패한 출처가 2건 있다."]},
        {"table_id": "T5", "title": "반응 부위 접근성",
         "file": V_REL + "/structure_visualization/"
                         "reaction_site_accessibility.csv",
         "report_priority": "medium",
         "caption_guidance": "Discovery Studio 가 읽은 좌표에서 구한 원자 "
                             "사이 거리와, 그 값에서 산술로 센 이웃 원자 수다.",
         "interpretation_limits": [
             "Discovery Studio 가 직접 계산한 값과 거기서 산술로 센 값이 "
             "구분돼 있다.",
             "정성적 비교이며 반응성 예측이 아니다."]},
    ]


# ---------------------------------------------------------------
# 보고서 구성 — §35 의 19쪽
# ---------------------------------------------------------------
def report_outline(summary, reactions):
    sections = [
        ("표지 및 요약", 1, [],
         ["대상 물질, 수행한 분석, 전체 판정을 한 쪽에 담는다.",
          "'최적 경로를 찾았다'로 쓰지 않는다. AI 예측 경로다."]),
        ("연구 목적과 범위", 1, [],
         ["무엇을 했고 무엇을 하지 않았는지 먼저 적는다.",
          "실험 수행은 이 과제의 범위가 아니다."]),
        ("모델과 방법", 2, ["T1", "F1"],
         ["모델 10종의 공식 출처와 버전을 적는다.",
          "실행 성공과 유효 결과 확보를 구분해 쓴다."]),
        ("역합성 경로 예측", 3, ["F2", "F3"],
         ["경로 359개, 고유 반응 357개, 전략군 59개.",
          "359개 경로와 357개 반응을 전부 나열하지 않는다.",
          "대표 경로는 R004, 단일 단계 X004."]),
        ("반응 조건 예측", 2, ["F4"],
         ["Parrot 조건 357/357, 후보 5,355개, 서로 다른 조합 1,432개.",
          "모순 없음 73건, 검토 필요 284건, 문헌 확인 0건.",
          "AI 제안 조건이며 실험 조건이 아니다."]),
        ("수율 예측 시도와 결과", 2, ["F4"],
         ["모델 호출 5,910회, 대상 714행, 채택된 수율 0건.",
          "원시 출력을 수율로 쓰지 않는다.",
          "기술적 구현은 GO, 유효한 수율 예측 목표 달성은 CONDITIONAL GO."]),
        ("문헌 검증과 모델 간 비교", 2, ["F5"],
         ["출처 11건, 식별자 11/11 실존 확인, 날조 0건.",
          "Level A 정확 일치는 X019 한 건.",
          "SynthEx 전략 3건이 AiZynthFinder 반응에 모두 대응했다.",
          "SynthEx 는 API 503 오류로 일부만 실행했다."]),
        ("MOPAC 양자화학 분석", 1, ["F6"],
         ["MOPAC PM7: 분자 13종, 입체구조 24개, 24/24 수렴.",
          "분자 13종과 입체구조 24개를 전부 나열하지 않는다. "
          "핵심 결과만 고르고 전체는 저장소에서 보게 한다.",
          "HOMO-LUMO gap 을 활성화 에너지로 쓰지 않는다.",
          "기체상 단일 구조 계산이다. 용매 효과를 넣지 않았다.",
          "궤도 공간 분포 그림은 만들지 않았다. 원자 전하 색칠과 "
          "isosurface 는 다른 것이다."]),
        ("EPI Suite 물성 분석", 1, ["F7"],
         ["EPI Suite: 분자 11종, BP/MP 포함 4개 모듈 성공.",
          "추정값이며 실험 측정값이 아니다.",
          "유리 염기 기준이다. 염 형태의 실험값과 직접 비교하지 않는다.",
          "log Kow 와 log D 를 섞어 쓰지 않는다.",
          "추정 끓는점을 실제 증류 온도로 읽지 않는다."]),
        ("Discovery Studio 구조 및 접근성 분석", 1, ["F8", "F9"],
         ["구조 7종 검증 통과, MOPAC 좌표와 최대 차이 0.00 Å.",
          "반응 부위 12곳을 분석했다.",
          "F9 의 3D 화면 이미지는 사용자가 직접 캡처한 것이다. "
          "SaveImage 자동 저장은 실패했고 원인은 밝히지 못했다.",
          "프로그램이 계산한 값과 그 뒤 산술로 얻은 값의 출처를 구분한다.",
          "접근성이 좋다고 수율이 높다고 쓰지 않는다. 정성 비교다."]),
        ("종합 논의 및 결론", 1, ["T2", "T3"],
         ["핵심 반응 세 건을 같은 항목으로 비교한다 — "
          "X004 는 AI 대표 경로, X009 는 모델 간 비교가 되는 반응, "
          "X019 는 문헌 근거가 있는 반응.",
          "세 반응의 강점을 각각 다르게 해석한다.",
          "새 종합 점수를 만들어 기존 경로 순위를 바꾸지 않는다.",
          "양자화학·물성·접근성 분석으로 실험 수율이 확정되지 않는다는 "
          "점을 명시한다.",
          "반응 메커니즘을 증명했다고 쓰지 않는다.",
          "연구 한계를 이 절 안에서 함께 정리한다. 숨기지도 "
          "부풀리지도 않는다.",
          "유효한 AI 수율 0건은 기록된 연구 한계다. 미완의 작업이 "
          "아니다."]),
        ("Skill 및 연구 재현성", 1, [],
         ["Skill 입력과 실행 순서, 재실행 방법을 적는다.",
          "새 물질은 입력 검증까지 확인했고 전체 실행은 아직 하지 않았다.",
          "하네스 비교는 아직 수행하지 않았다. 했다고 쓰지 않는다.",
          "GUI 프로그램의 이미지 재현 한계를 함께 적는다."]),
        ("참고문헌", 1, ["T4"],
         ["실제 확인한 출처 11건만 적는다. 없는 문헌을 만들지 않는다.",
          "모델과 프로그램의 공식 저장소 주소를 빠뜨리지 않는다.",
          "원문을 확인하지 못한 2건은 그 사실을 적는다."]),
    ]
    out, total = [], 0
    for i, (title, pages, figs, notes) in enumerate(sections, 1):
        total += pages
        out.append({"order": i, "section": title, "page_budget": pages,
                    "figures_tables": figs, "writing_notes": notes})
    return {
        "target_pages": 20,
        "planned_pages": total,
        "language": "한국어",
        "writer": "Solar Pro4",
        "rule": "이 파일은 구성 계획이다. 본문은 Solar Pro4 가 쓴다. "
                "다른 모델이 본문을 미리 써 두지 않았다.",
        "key_reactions": [r["reaction_id"] for r in reactions],
        "global_writing_rules": [
            "AI 예측, 문헌 실험 결과, 계산값, 정성 해석을 서로 다른 종류로 "
            "구분해 쓴다.",
            "AI 예측 수율과 문헌 실험 수율을 하나의 숫자로 합치지 않는다.",
            "'최적', '성공', '정확도 100%' 같은 말을 근거 없이 쓰지 않는다.",
            "경로 359개와 반응 357개를 섞어 쓰지 않는다.",
            "유리 염기와 브로민화수소산염을 같은 물질로 쓰지 않는다.",
            "RDKit 결과를 EPI Suite 결과로 적지 않는다.",
            "대체 그림을 Discovery Studio 화면 이미지로 적지 않는다.",
            "실험으로 검증한 결과는 이 과제에 없다고 분명히 적는다.",
        ],
        "sections": out,
    }


# ---------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=None,
                    help="물질 결과 폴더 (저장소 기준 상대 경로). "
                         "기본: " + DEFAULT_RESULTS_REL)
    args = ap.parse_args()
    if args.results_dir:
        global V_REL
        V_REL = args.results_dir.replace("\\", "/").rstrip("/")

    root = args.root
    out = os.path.join(root, V_REL, "integrated_analysis")
    os.makedirs(os.path.join(out, "figures"), exist_ok=True)

    results = load(os.path.join(out, "integrated_results.json"), {})
    summary = load(os.path.join(out, "integrated_summary.json"), {})
    reactions = results.get("key_reactions", [])

    # F1 만 새로 만든다
    png = draw_pipeline(root, os.path.join(out, "figures",
                                           "F1_pipeline_overview.png"))
    print("새로 만든 그림: %s" % os.path.relpath(png, root))

    figs, excluded = figure_plan(root)
    missing = [f["figure_id"] for f in figs if not f["image_exists"]]
    with open(os.path.join(out, "figure_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "policy": "이미 있는 그림 중 읽을 만한 것은 다시 만들지 않았다. "
                      "새로 만든 것은 F1 하나다. "
                      "실제 자료가 없는 그림은 뺐다.",
            "report_figure_count": len(figs),
            # 목록을 손으로 적지 않는다. F9 를 넣고도 목록을 안 고쳐
            # 집계가 어긋난 적이 있다.
            "newly_generated": [f["figure_id"] for f in figs
                                if not f["reuse"]],
            "reused_from_earlier_phases": [f["figure_id"] for f in figs
                                           if f["reuse"]],
            "missing_images": missing,
            "figures": figs,
            "captions_written_for": CAPTIONS_WRITTEN_FOR,
            "captions_match_analyzed_substance":
                V_REL == CAPTIONS_WRITTEN_FOR,
            "caption_warning": caption_warning(),
            "excluded": excluded,
        }, fh, ensure_ascii=False, indent=1)
    print("보고서 그림 %d개 (새로 만든 것 %d, 재사용 %d) / 파일 없는 것 %d"
          % (len(figs), sum(1 for f in figs if not f["reuse"]),
             sum(1 for f in figs if f["reuse"]), len(missing)))

    tables = table_plan()
    tmiss = [t["table_id"] for t in tables if not exists(root, t["file"])]
    for t in tables:
        t["file_exists"] = exists(root, t["file"])
        t["row_count"] = len(read_csv(os.path.join(
            root, t["file"].replace("/", os.sep))))
    with open(os.path.join(out, "table_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"table_count": len(tables), "missing_files": tmiss,
                   "tables": tables}, fh, ensure_ascii=False, indent=1)
    print("보고서 표 %d개 / 파일 없는 것 %d" % (len(tables), len(tmiss)))

    outline = report_outline(summary, reactions)
    with open(os.path.join(out, "report_outline.json"), "w",
              encoding="utf-8") as fh:
        json.dump(outline, fh, ensure_ascii=False, indent=1)
    print("보고서 구성: %d개 절, 계획 %d쪽 (상한 %d쪽)"
          % (len(outline["sections"]), outline["planned_pages"],
             outline["target_pages"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
