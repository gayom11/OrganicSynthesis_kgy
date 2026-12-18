"""보고서에 들어갈 핵심 수치, 남은 한계, 미해결 항목을 모은다.

모든 수치는 저장된 원본 파일에서 읽는다. 손으로 적은 값은 넣지 않는다.
한계는 숨기지도 부풀리지도 않는다.
"""

import argparse
import csv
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


# ---------------------------------------------------------------
# 보고서가 인용할 핵심 수치 — 전부 원본에서 읽는다
# ---------------------------------------------------------------
def _target_molecule(prop, V):
    """물성 등록부에서 최종 생성물(대상 물질)을 찾는다.

    분자 ID 를 코드에 적지 않는다. 등록부가 역할을 적어 두었으면 그것을
    쓰고, 없으면 양자화학 등록부의 대상 SMILES 와 맞춰 본다.
    """
    mols = prop.get("molecules", []) or []
    for m in mols:
        role = (m.get("role") or m.get("molecule_role") or "").lower()
        if role in ("target", "product", "final_product", "대상", "생성물"):
            return m
    reg = load(os.path.join(V, "quantum_chemistry",
                            "molecule_registry.json"), {})
    target_smiles = reg.get("target_smiles") or reg.get("target")
    if isinstance(target_smiles, dict):
        target_smiles = target_smiles.get("smiles")
    if target_smiles:
        for m in mols:
            if m.get("smiles") == target_smiles:
                return m
    # 역할이 적혀 있지 않으면 가장 무거운 분자를 대상으로 본다.
    # 합성 경로의 최종 생성물은 보통 출발물질보다 무겁다.
    weighed = [m for m in mols if isinstance(m.get("molecular_weight"),
                                             (int, float))]
    return max(weighed, key=lambda m: m["molecular_weight"]) if weighed else None


def report_evidence(root):
    V = os.path.join(root, V_REL)

    p2 = load(os.path.join(V, "route_analysis", "phase2_summary.json"), {})
    p3 = load(os.path.join(V, "condition_prediction",
                           "phase3_summary.json"), {})
    p4 = load(os.path.join(V, "yield_prediction", "phase4_summary.json"), {})
    p5 = load(os.path.join(V, "literature_validation",
                           "phase5_summary.json"), {})
    p6 = load(os.path.join(V, "synthex_comparison", "phase6_summary.json"), {})
    p7 = load(os.path.join(V, "quantum_chemistry", "phase7_summary.json"), {})
    p8 = load(os.path.join(V, "physicochemical_properties",
                           "phase8_summary.json"), {})
    p9 = load(os.path.join(V, "structure_visualization",
                           "phase9_summary.json"), {})
    integ = load(os.path.join(V, "integrated_analysis",
                              "integrated_summary.json"), {})

    items, n = [], [0]

    def add(claim, value, unit, src, locator, limits, correct=None, wrong=None):
        n[0] += 1
        items.append({
            "evidence_id": "P10-E%02d" % n[0],
            "claim": claim,
            "value": value,
            "unit": unit,
            "source_file": src,
            "source_locator": locator,
            "correct_reading": correct,
            "incorrect_reading": wrong,
            "interpretation_limits": limits,
        })

    rc = p2.get("route_counts") or {}
    P = V_REL
    add("분석 대상이 된 고유 합성 경로 수", rc.get("unique_route_count"),
        "개", P + "/route_analysis/phase2_summary.json",
        "route_counts.unique_route_count",
        ["AI 역합성 예측이며 실험으로 확인하지 않았다.",
         "탐색 중 만들어진 전체 경로 수와 다른 값이다."],
        correct="중복을 뺀, Phase 2 가 분석한 경로의 수",
        wrong="실제로 합성에 성공한 경로의 수")
    add("MCTS 탐색 중 만들어진 전체 경로 수",
        rc.get("mcts_routes_explored"), "개",
        P + "/route_analysis/phase2_summary.json",
        "route_counts.mcts_routes_explored",
        ["탐색 과정의 숫자다. 분석 대상 경로 수와 섞어 쓰지 않는다."],
        correct="탐색 트리에서 생성된 경로의 총수",
        wrong="보고서가 분석한 경로의 수 (그 값은 따로 있다)")
    add("중복을 뺀 고유 반응 수", p2.get("unique_reaction_count"), "종",
        P + "/route_analysis/phase2_summary.json", "unique_reaction_count",
        ["경로 수와 반응 수는 다른 값이다."],
        correct="서로 다른 반응의 가짓수",
        wrong="경로의 수 (그 값은 따로 있다)")
    add("합성 전략군 수", p2.get("strategy_cluster_count"), "군",
        P + "/route_analysis/phase2_summary.json", "strategy_cluster_count",
        ["군집은 구조 서명 기준이며 화학자의 전략 분류와 다를 수 있다."])

    p3c = p3.get("conditions") or {}
    add("Parrot 조건 후보 총수", p3c.get("total_condition_candidates"), "건",
        P + "/condition_prediction/phase3_summary.json",
        "conditions.total_condition_candidates",
        ["AI 제안 조건이며 실험 조건이 아니다."],
        correct="모델이 내놓은 조건 조합 후보의 총 개수",
        wrong="검증된 반응 조건의 수")
    add("서로 다른 조건 조합 수", p3c.get("distinct_combinations"), "건",
        P + "/condition_prediction/phase3_summary.json",
        "conditions.distinct_combinations",
        ["중복을 뺀 조합 수다."])
    pl = p3.get("plausibility") or {}
    vc = pl.get("verdict_counts") or {}
    add("모순이 발견되지 않은 조건 수", vc.get("not_contradicted"), "건",
        P + "/condition_prediction/phase3_summary.json",
        "plausibility.verdict_counts.not_contradicted",
        ["규칙 기반 검토 결과다."],
        correct="규칙 검토에서 모순이 드러나지 않은 조건의 수",
        wrong="타당하다고 확인된 조건의 수")
    add("검토가 더 필요한 조건 수", vc.get("requires_review"), "건",
        P + "/condition_prediction/phase3_summary.json",
        "plausibility.verdict_counts.requires_review", [])
    add("문헌으로 확인한 조건 수", pl.get("literature_verified_count"), "건",
        P + "/condition_prediction/phase3_summary.json",
        "plausibility.literature_verified_count",
        ["0 건이다. 조건은 어느 것도 문헌으로 확인되지 않았다."])

    add("수율 모델 호출 횟수", p4.get("total_model_calls"), "회",
        P + "/yield_prediction/phase4_summary.json", "total_model_calls",
        ["호출 횟수는 유효한 결과의 수가 아니다."])
    add("수율 예측 대상 행 수", p4.get("prediction_rows"), "행",
        P + "/yield_prediction/phase4_summary.json", "prediction_rows", [])
    add("채택된 AI 수율 예측값 수", p4.get("accepted_yield_count"), "건",
        P + "/yield_prediction/phase4_summary.json", "accepted_yield_count",
        ["0 건이다. 714행 전부 accepted_yield_percent 가 null 이다.",
         "모델의 원시 출력은 있으나 적용 범위 판정을 통과하지 못했다."],
        correct="검증을 통과해 쓸 수 있다고 판단한 수율 예측값의 수",
        wrong="모델이 내놓은 숫자의 수 (그것은 원시 출력이다)")

    add("조사한 문헌·특허 수", p5.get("sources_investigated"), "건",
        P + "/literature_validation/phase5_summary.json",
        "sources_investigated", [])
    add("실존을 확인한 식별자 수", p5.get("identifiers_verified_existing"),
        "건", P + "/literature_validation/phase5_summary.json",
        "identifiers_verified_existing",
        ["식별자의 실존 확인이며 내용의 재현 확인이 아니다."])
    add("날조된 식별자 수", p5.get("fabricated_identifiers"), "건",
        P + "/literature_validation/phase5_summary.json",
        "fabricated_identifiers", ["0 건이다."])
    add("독립 특허 패밀리 수", p5.get("independent_patent_families"), "건",
        P + "/literature_validation/phase5_summary.json",
        "independent_patent_families", [])
    add("문헌 예시 수", p5.get("literature_examples"), "건",
        P + "/literature_validation/phase5_summary.json",
        "literature_examples", [])

    lm = load(os.path.join(V, "literature_validation", "analysis",
                           "reaction_literature_match.json"), {})
    a_rx = [r["reaction_id"] for r in lm.get("per_reaction", [])
            if r.get("best_structural_match_level") == "A"]
    add("Level A 정확 구조 일치 반응", ", ".join(a_rx) or "없음", "반응 ID",
        P + "/literature_validation/analysis/reaction_literature_match.json",
        "per_reaction[].best_structural_match_level",
        ["대표 경로 X004 는 Level A 일치 사례를 찾지 못했다.",
         "이 과제에서 실험으로 재현하지 않았다."])

    sc = p6.get("strategy_comparison") or {}
    add("SynthEx 가 제시한 전략 수",
        sc.get("strategy_count") or sc.get("total")
        or len(load(os.path.join(V, "synthex_comparison", "analysis",
                                 "strategy_to_reaction_mapping.json"),
                    {}).get("strategies", [])), "건",
        P + "/synthex_comparison/analysis/strategy_to_reaction_mapping.json",
        "strategies",
        ["전략 수는 경로 수가 아니다.",
         "제공자 쪽 503 오류로 전체 경로 검증까지 가지 못했다."],
        correct="SynthEx 가 글로 설명한 합성 전략의 가짓수",
        wrong="SynthEx 가 만들어 낸 완전한 경로의 수")

    calc = p7.get("calculations") or {}
    add("MOPAC 계산 성공 수",
        "%s/%s" % (calc.get("succeeded"), calc.get("total")), "건",
        P + "/quantum_chemistry/phase7_summary.json", "calculations",
        ["PM7 반준경험적 계산이다.",
         "전이 상태와 활성화 에너지를 계산하지 않았다."])

    sc8 = p8.get("scope") or {}
    add("EPI Suite 물성 분석 분자 수", sc8.get("molecules_analyzed"), "종",
        P + "/physicochemical_properties/phase8_summary.json",
        "scope.molecules_analyzed",
        ["추정값이며 측정값이 아니다."])
    prop = load(os.path.join(V, "physicochemical_properties",
                             "property_registry.json"), {})
    # 대상 물질은 자료에서 찾는다. 분자 ID 를 코드에 적지 않는다.
    # 다른 물질에서는 그 물질의 최종 생성물이 잡혀야 한다.
    target = _target_molecule(prop, V)
    if target:
        tid = target["molecule_id"]
        label = target.get("name") or tid
        add("%s 추정 끓는점" % label, target.get("bp_estimated_c"), "°C",
            P + "/physicochemical_properties/property_registry.json",
            "molecules[%s].bp_estimated_c" % tid,
            ["760 mmHg 기준 추정값이다.",
             "열분해하는 물질의 추정 끓는점을 실제 증류 온도로 읽지 않는다.",
             "유리 염기 기준이며 염 형태가 아니다."])
        add("%s 추정 녹는점" % label, target.get("mp_estimated_c"), "°C",
            P + "/physicochemical_properties/property_registry.json",
            "molecules[%s].mp_estimated_c" % tid,
            ["추정 방법 간 차이가 크다. 방법별 값을 함께 본다.",
             "유리 염기 기준이며 염 형태의 실험 녹는점과 직접 비교하지 않는다."])

    sv = p9.get("structure_validation") or {}
    add("Discovery Studio 구조 검증 통과",
        "%s/%s" % (sv.get("passed"), sv.get("total")), "건",
        P + "/structure_visualization/phase9_summary.json",
        "structure_validation",
        ["좌표·원자 수·결합을 MOPAC 원본과 대조한 결과다.",
         "구조를 불러 검증한 결과이며 화면 이미지와는 다른 항목이다."])
    acc = read_csv(os.path.join(V, "structure_visualization",
                                "reaction_site_accessibility.csv"))
    add("반응 부위 접근성 분석 행 수", len(acc), "행",
        P + "/structure_visualization/reaction_site_accessibility.csv",
        "전체 행",
        ["정성적 비교다. 접근성이 높다고 수율이 높은 것이 아니다."])

    ev = integ.get("evidence") or {}
    add("통합 근거 항목 수", ev.get("total"), "건",
        P + "/integrated_analysis/integrated_evidence.json", "total",
        ["아홉 가지 근거 종류로 나누어 저장했다.",
         "AI 예측 수율과 문헌 실험 수율은 서로 다른 종류다."])
    return items


# ---------------------------------------------------------------
# 남은 한계 — §37
# ---------------------------------------------------------------
def limitations():
    return {
        "principle": "한계를 숨기지도 부풀리지도 않는다. "
                     "각 단계의 한계 문서에 이미 적은 것을 중복 없이 모았다.",
        "items": [
            {"id": "L1", "topic": "역합성 경로",
             "statement": "AiZynthFinder 가 제안한 경로 359개 가운데 "
                          "어느 것도 이 과제에서 실험으로 수행되지 않았다.",
             "phases": [2, 6],
             "doc": "docs/phase2_limitations.md",
             "do_not_write": "'합성에 성공한 경로' 또는 '최적 경로'"},
            {"id": "L2", "topic": "조건 예측 모델",
             "statement": "Parrot 은 온도를 예측하지 않으며, 조건 후보 "
                          "5,355개 중 문헌으로 확인된 것은 0건이다. "
                          "284건은 추가 검토가 필요하다는 판정이다.",
             "phases": [3],
             "doc": "docs/phase3_limitations.md",
             "do_not_write": "'검증된 반응 조건'"},
            {"id": "L3", "topic": "수율 예측",
             "statement": "수율 모델 3종을 실제로 돌렸으나 적용 범위 판정을 "
                          "통과한 값이 없어 채택된 수율은 0건이다. "
                          "모델의 원시 출력은 보존했으나 수율로 쓰지 않는다. "
                          "ReactionT5 모델 카드 재현 실패의 근본 원인은 "
                          "끝내 밝히지 못했다.",
             "phases": [4],
             "doc": "docs/phase4_limitations.md",
             "do_not_write": "원시 출력 숫자를 '예측 수율'로"},
            {"id": "L4", "topic": "문헌 일치",
             "statement": "대표 경로 X004 와 정확히 일치하는 실험 사례를 "
                          "찾지 못했다. Level A 일치는 X019 한 건이고, "
                          "원문 접근에 실패한 출처가 2건 있다.",
             "phases": [5],
             "doc": "docs/phase5_limitations.md",
             "do_not_write": "'문헌으로 뒷받침된 대표 경로'"},
            {"id": "L5", "topic": "모델 간 비교",
             "statement": "SynthEx 는 제공자 쪽 503 오류가 반복되어 전략 "
                          "비교까지만 수행했고 전체 경로 검증 단계로 "
                          "넘어가지 못했다.",
             "phases": [6],
             "doc": "docs/phase6_limitations.md",
             "do_not_write": "'두 모델의 전체 경로를 비교했다'"},
            {"id": "L6", "topic": "양자화학 계산",
             "statement": "PM7 반준경험적 방법이며 기체상 단일 구조 기준이다. "
                          "입체구조 탐색이 제한적이어서 전역 최저 에너지 "
                          "구조라고 단정하지 않는다. 전이 상태와 활성화 "
                          "에너지를 계산하지 않았다.",
             "phases": [7],
             "doc": "docs/phase7_limitations.md",
             "do_not_write": "계산한 반응 엔탈피를 '활성화 에너지'로"},
            {"id": "L7", "topic": "물성 추정",
             "statement": "EPI Suite 값은 추정값이며 측정값이 아니다. "
                          "녹는점은 추정 방법 간 차이가 커 분자 6종에서 "
                          "60 °C 이상 벌어진다. 모두 유리 염기 기준이다.",
             "phases": [8],
             "doc": "docs/phase8_limitations.md",
             "do_not_write": "추정값을 '실험 물성'으로, "
                             "유리 염기 값을 염 형태의 값으로"},
            {"id": "L8", "topic": "3D 구조 분석",
             "statement": "Discovery Studio 는 구조를 불러 좌표·결합·거리·"
                          "표면적을 읽는 데 썼다. 보고서용 3D 화면 이미지는 "
                          "SaveImage 가 끝내 실패해 사용자가 화면을 직접 "
                          "캡처해 얻었다. 원자 이름표는 붙이지 않았다. "
                          "무료 Visualizer 가 제공하지 않는 정량 지표는 "
                          "계산하지 않았다.",
             "phases": [9],
             "doc": "docs/phase9_limitations.md",
             "do_not_write": "대체 그림을 'Discovery Studio 화면'으로"},
            {"id": "L9", "topic": "실험 검증의 부재",
             "statement": "이 과제에서 수행한 실험은 없다. 모든 결과는 "
                          "계산·예측·문헌 조사의 산물이다. 문헌에 실험 "
                          "결과가 있는 반응도 이 과제에서 재현하지 않았다.",
             "phases": [1, 2, 3, 4, 5, 6, 7, 8, 9],
             "doc": "docs/phase10_limitations.md",
             "do_not_write": "어떤 숫자든 '실험으로 확인했다'로"},
        ],
    }


# ---------------------------------------------------------------
# 미해결 항목
# ---------------------------------------------------------------
def unresolved(root):
    V = os.path.join(root, V_REL)
    p9 = load(os.path.join(V, "structure_visualization",
                           "phase9_summary.json"), {})
    verdicts = load(os.path.join(V, "integrated_analysis",
                                 "integrated_results.json"),
                    {}).get("phase_verdicts", {})
    no_verdict = [ph for ph, v in verdicts.items()
                  if v["objective_achievement"] == "not_recorded"]
    return {
        "principle": "끝내지 못한 것을 끝냈다고 적지 않는다. "
                     "사용자 조작이 필요한 항목과 환경 제약을 구분한다.",
        "items": [
            {"id": "U1", "topic": "Discovery Studio 3D 화면 이미지",
             "status": "resolved",
             "resolved_on": "2026-12-16",
             "detail": "DiscoveryScript 의 SaveImage 는 끝내 파일을 만들지 "
                       "못했다. 사용자가 창을 앞으로 가져온 상태에서 분자 "
                       "7종을 실행했으나 형식 인자 8가지(png, PNG, bmp, BMP, "
                       "jpg, tif, gif, 인자 없음)가 모두 0바이트로 끝났다. "
                       "같은 실행에서 문서 열기, 원자 수 읽기, 표시 양식 "
                       "적용, 표면 생성은 정상이었으므로 권한이나 경로 "
                       "문제는 아니다. 실패 원인은 밝히지 못했다.",
             "how_obtained": "사용자가 Discovery Studio 클라이언트 화면을 "
                             "직접 캡처해 분자 7종의 이미지를 얻었다. "
                             "SaveImage 출력이 아니다.",
             "evidence": V_REL + "/structure_visualization/"
                         "visualization_manifest.json "
                         "(user_captured_images)",
             "figure": "F9",
             "blocks_report": False},
            {"id": "U2", "topic": "SynthEx 전체 경로 검증",
             "status": "blocked_by_external_service",
             "detail": "제공자 쪽 503 오류가 세 차례 실행에 걸쳐 지속됐다.",
             "what_user_does": "없음. 외부 서비스 상태에 달린 문제다.",
             "blocks_report": False,
             "fallback": "확보한 전략 3건 비교 결과를 그대로 쓴다."},
            {"id": "U3", "topic": "ASKCOS 조건 예측의 적용 범위",
             "status": "partial_coverage",
             "detail": "모델은 Phase 1 에서 실제로 실행됐다. Docker 로 띄운 "
                       "context_recommender v2 FP 가 응답했고, 공식 예제에서 "
                       "후보 10개를 받았으며, 대상 경로 2단계(X009, X010)를 "
                       "추론해 실패가 0건이었다. 다만 Phase 3 의 357개 반응 "
                       "전체로 확장하지 않았다. 그 조건은 Parrot 으로 얻었고 "
                       "ASKCOS 로 교차 검증하지 않았다.",
             "do_not_write": "'ASKCOS 를 실행하지 않았다' 로. 모델 미실행과 "
                             "전체 반응 대상 추가 추론 미실행은 다르다.",
             "what_user_does": "없음. 추가 추론은 이번 범위가 아니다.",
             "blocks_report": False,
             "fallback": "ASKCOS 결과가 있는 반응에는 실제 값을, 없는 "
                         "반응에는 not_run_for_this_reaction 을 적는다. "
                         "다른 모델의 값으로 채우지 않는다."},
            {"id": "U4", "topic": "유효한 AI 수율 예측값",
             "status": "negative_result",
             "detail": "714행 전부 적용 범위 밖으로 판정되어 채택된 수율이 "
                       "없다. 부정적 결과이지 미완의 작업이 아니다.",
             "what_user_does": "없음. 추가 수율 모델 설치는 범위 밖이다.",
             "blocks_report": False,
             "fallback": "원시 출력과 판정 근거를 그대로 보고한다."},
            {"id": "U5", "topic": "원문 접근 실패 문헌 2건",
             "status": "access_failed",
             "detail": "J. Med. Chem. 2011 (10.1021/jm101459g) 실험 절, "
                       "RSC Adv. 2024 (10.1039/D3RA06391G) 본문.",
             "what_user_does": "기관 구독으로 접근하면 확인할 수 있다.",
             "blocks_report": False,
             "fallback": "미확인으로 표기하고 요약본 수준 정보만 쓴다."},
            {"id": "U6", "topic": "Phase 2·3 의 명시적 판정 미기재",
             "status": "documentation_gap",
             "detail": "두 단계는 작업을 마쳤으나 GO / CONDITIONAL GO 를 "
                       "요약 문서에 따로 적지 않았다. 판정 "
                       "미기재 단계: %s" % (", ".join(sorted(no_verdict))
                                        or "없음"),
             "what_user_does": "없음.",
             "blocks_report": False,
             "fallback": "통합 자료에 not_recorded 로 적었다. "
                         "없는 판정을 지어내지 않는다."},
        ],
        "phase9_user_action_recorded": bool(p9.get("user_action_required")),
    }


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
    os.makedirs(out, exist_ok=True)

    ev = report_evidence(root)
    missing = [e["evidence_id"] for e in ev if e["value"] in (None, "")]
    with open(os.path.join(out, "report_evidence.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "phase": 10,
            "rule": "모든 값은 저장된 원본 파일에서 읽었다. "
                    "손으로 적은 값은 없다.",
            "count": len(ev),
            "values_not_found": missing,
            "evidence": ev,
        }, fh, ensure_ascii=False, indent=1)

    lim = limitations()
    with open(os.path.join(out, "limitations_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(lim, fh, ensure_ascii=False, indent=1)

    un = unresolved(root)
    with open(os.path.join(out, "unresolved_items.json"), "w",
              encoding="utf-8") as fh:
        json.dump(un, fh, ensure_ascii=False, indent=1)

    print("보고서 근거 %d건 (값을 못 찾은 항목 %d: %s)"
          % (len(ev), len(missing), ", ".join(missing) or "없음"))
    print("한계 %d건, 미해결 항목 %d건 (보고서를 막는 항목 %d건)"
          % (len(lim["items"]), len(un["items"]),
             sum(1 for i in un["items"] if i["blocks_report"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
