# -*- coding: utf-8 -*-
"""보티옥세틴 전용 합성 전략 해석 모듈.

범용 전략 분류(classify_strategies.py) 가 만든 구조적 특징에
보티옥세틴 화학에 맞는 이름과 해석을 붙인다.

여기에만 대상 물질 특화 지식을 둔다. 다른 약물에는 이 모듈이 적용되지 않으며,
적용되지 않으면 범용 이름이 그대로 쓰인다.

보티옥세틴 구조 특징:
 - 두 개의 방향족 고리 (2,5-다이메틸페닐 / 1,2-이치환 페닐)
 - 피페라진 고리
 - 두 방향족 고리를 잇는 티오에터(C-S) 결합
 - 2,5-다이메틸 치환기
"""
from __future__ import annotations

TARGET_INCHIKEY_SKELETON = "YQNWZWMKLDQSAC"
TARGET_CANONICAL = "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1"

PIPERAZINE_RING = "C1CNCCN1"

STRUCTURE_NOTES = {
    "aromatic_rings": 2,
    "piperazine": True,
    "thioether": True,
    "methyl_substituents": 2,
}


def applies_to(target_canonical_smiles, target_inchikey):
    """이 해석 모듈을 쓸 대상인지 판정한다."""
    if target_inchikey and target_inchikey.split("-")[0] == TARGET_INCHIKEY_SKELETON:
        return True
    return target_canonical_smiles == TARGET_CANONICAL


def describe_strategy(features):
    """범용 특징에서 보티옥세틴 합성 전략 이름과 해석을 만든다.

    features 는 classify_strategies.generic_features() 의 결과이다.
    """
    seq = list(features.get("forward_class_sequence") or [])
    piperazine_constructed = features.get("piperazine_ring_constructed")
    n_steps = features.get("total_reaction_count")

    cs = "C-S 결합 형성"
    cn = "C-N 결합 형성"
    ring = "고리 형성 (C-N 2개)"

    name = None
    desc = None
    advantages = []
    limits = []

    if n_steps == 1:
        name = "1단계 — 고도로 관능화된 출발물질 직접 결합"
        desc = ("두 방향족 조각을 한 번에 잇는다. 피페라진이 이미 붙어 있는 "
                "아릴 단편을 출발물질로 쓴다.")
        advantages = ["단계 수가 가장 적다", "중간체 분리가 필요 없다"]
        limits = ["출발물질 자체가 목표 분자와 매우 가까워 실질적인 합성 부담이 "
                  "출발물질 공급으로 옮겨간다",
                  "2-치환 페닐피페라진의 확보 가능성과 가격을 확인하지 않았다"]
    elif seq == [cs, cn]:
        name = "C-S 먼저 — 티오에터 연결 후 피페라진 도입"
        desc = ("먼저 두 방향족 고리를 티오에터로 잇고, 그다음 남은 자리에 "
                "피페라진을 도입한다.")
        advantages = ["다이아릴 싸이오에터 중간체가 비교적 안정하다",
                      "피페라진 도입이 마지막이라 염기성 아민을 늦게 들여온다"]
        limits = ["마지막 C-N 결합이 이웃한 싸이오에터의 입체·배위 영향을 받을 수 있다",
                  "피페라진의 두 질소 중 한쪽만 반응시켜야 하므로 이중 아릴화가 경쟁한다"]
    elif seq == [cn, cs]:
        name = "C-N 먼저 — 피페라진 도입 후 티오에터 연결"
        desc = ("먼저 아릴 단편에 피페라진을 붙이고, 그다음 티오에터 결합으로 "
                "두 번째 방향족 고리를 잇는다.")
        advantages = ["티오에터 형성이 마지막이라 황의 촉매 피독 위험이 뒤로 밀린다"]
        limits = ["유리 피페라진 NH 가 남아 있으면 이후 금속 촉매 단계에서 "
                  "배위·부반응을 일으킬 수 있다",
                  "피페라진의 이중 아릴화가 경쟁한다"]
    elif seq == [cs, ring]:
        name = "C-S 먼저 — 티오에터 연결 후 피페라진 고리 구축"
        desc = ("티오에터로 두 고리를 이은 뒤, 아릴 아민과 비스(2-할로에틸)아민의 "
                "이중 N-알킬화로 피페라진 고리를 만든다.")
        advantages = ["미리 만들어진 피페라진이 필요 없다",
                      "비스(2-할로에틸)아민은 값싼 범용 시약이다"]
        limits = ["고리화 단계에서 분자간 과알킬화와 올리고머화가 경쟁한다",
                  "아릴 아민의 친핵성이 낮아 고리화에 가혹한 조건이 필요할 수 있다"]
    elif seq == [ring, cs]:
        name = "피페라진 고리 구축 먼저 — 이후 티오에터 연결"
        desc = ("아릴 아민에서 피페라진 고리를 먼저 만들고, 그다음 티오에터 "
                "결합으로 두 방향족 고리를 잇는다.")
        advantages = ["피페라진 고리 구축을 단순한 기질에서 수행한다"]
        limits = ["고리화 단계의 과알킬화 문제가 그대로 남는다",
                  "생성된 유리 피페라진 NH 가 이후 C-S 단계에 간섭할 수 있다"]
    else:
        return None

    if piperazine_constructed:
        desc += " 피페라진 고리를 경로 안에서 만든다."
    elif piperazine_constructed is False:
        desc += " 피페라진은 이미 만들어진 것을 쓴다."

    return {
        "strategy_name": name,
        "description": desc,
        "potential_advantages": advantages,
        "identified_limits": limits,
        "interpretation_source": "strategy_vortioxetine.py",
        "evidence": ("정방향 반응 유형 순서 %s; 피페라진 고리 구축 여부 %s"
                     % (" → ".join(seq) if seq else "없음", piperazine_constructed)),
    }


def key_bond_timing(route, features):
    """핵심 결합 형성 시점을 정리한다 (보티옥세틴 해석용)."""
    out = {"c_s_bond_step": None, "c_n_aryl_bond_step": None,
           "piperazine_ring_step": None}
    steps = sorted(route["reactions"], key=lambda x: -(x["depth_from_target"] or 0))
    for i, s in enumerate(steps, start=1):
        cls = s.get("reaction_class")
        if cls == "C-S 결합 형성" and out["c_s_bond_step"] is None:
            out["c_s_bond_step"] = i
        elif cls == "C-N 결합 형성" and out["c_n_aryl_bond_step"] is None:
            out["c_n_aryl_bond_step"] = i
        elif cls == "고리 형성 (C-N 2개)" and out["piperazine_ring_step"] is None:
            out["piperazine_ring_step"] = i
    out["forward_step_count"] = len(steps)
    return out
