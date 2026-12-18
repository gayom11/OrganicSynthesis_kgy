#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""압축하다 빠뜨리면 안 되는 것들을 검사한다.

Solar Pro4 에게 분량을 줄이라고 하면 그림 줄이나 핵심 수치를 함께
지우는 일이 있다. 실제로 9절의 그림 6이 그렇게 사라졌다. 조립 전에
여기서 걸러 낸다.

검사 항목은 세 가지다. 그림 여덟 장이 제 번호로 제자리에 있는지,
표 자리표 세 개가 해당 절에 있는지, 그리고 반드시 남아야 할 수치가
본문에 있는지다.
"""
import argparse
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEC = os.path.join(HERE, "sections")

# (그림 번호, 어느 절에 있어야 하는가, 파일 이름 조각)
FIGURES = [
    (1, 4, "rpt_reaction_class_distribution.png"),
    (2, 4, "fig14_primary_route.png"),
    (3, 4, "fig15_alternative_route.png"),
    (4, 7, "rpt_three_values.png"),
    (5, 8, "fig3_reaction_site_charges.png"),
    (6, 9, "fig1_bp_mp_comparison.png"),
    (7, 10, "fig1_reaction_site_accessibility.png"),
    (8, 10, "fig3_dsv_3d_structures.png"),
]

PLACEHOLDERS = {5: "{{TABLE_CONDITIONS}}", 6: "{{TABLE_YIELD_MODELS}}",
                11: "{{TABLE_ROUTE_COMPARISON}}"}

# 보고서 전체에 적어도 한 번은 남아야 하는 값.
NUMBERS = [
    ("고유 경로 수", r"359"),
    ("고유 반응 수", r"357"),
    ("전체 반응 단계 수", r"1,201"),
    ("C-S 고유 반응 수", r"175"),
    ("수율 모델 호출 횟수", r"5,910"),
    ("수율 예측 행 수", r"714"),
    ("문헌 실험 수율", r"50(\.0)?\s*%"),
    ("문헌 수율 특허", r"US9920021B2"),
    ("BH 겹친 행 수", r"4,312"),
    ("BH 결정계수", r"0\.72"),
    ("ORD 독립 결정계수", r"0\.3[0-9]"),
    ("피페라진 음의 결정계수", r"−0\.174|-0\.174"),
    ("보티옥세틴 생성열", r"39\.289"),
    ("HOMO-LUMO gap", r"7\.979"),
    ("추정 끓는점", r"425\.93"),
    ("추정 녹는점", r"174\.64"),
    ("log Kow", r"4\.9363"),
    ("MOPAC 수렴", r"24/24"),
    ("구조 검증 통과", r"7/7"),
    ("반응 부위 수", r"12곳"),
    ("회귀 시험 수", r"561"),
    ("범용 코드 결함 수", r"20건"),
    ("조건 후보 수", r"5,355"),
    ("모순 없음 반응 수", r"73"),
    ("검토 필요 반응 수", r"284"),
    ("문헌 출처 수", r"11건"),
    ("문헌 예시 수", r"18건"),
]

# 반드시 남아야 하는 서술.
PHRASES = [
    ("X019 가 유일한 Level A", r"X019.{0,40}Level A|Level A.{0,40}X019"),
    ("X004 는 Level A·B 없음", r"X004.{0,60}(Level A·B|Level A).{0,20}(없|찾지 못)"),
    ("자동 이미지 저장 실패", r"SaveImage|자동 저장"),
    ("사용자 직접 캡처", r"직접 캡처"),
    ("채택된 AI 수율 0건", r"채택(된)?\s*(AI\s*)?수율[^.]{0,20}0건"),
    ("CONDITIONAL GO", r"CONDITIONAL GO"),
    ("아세트아미노펜 검증", r"아세트아미노펜"),
    # --- Phase 16 에서 바로잡은 사실들 -------------------------------
    # 이 네 가지는 원시 기록과 어긋났던 서술이다. 다시 틀리면 여기서
    # 잡는다.
    ("ASKCOS 조건은 X009 와 X010 두 건",
     r"X009\s*(와|과|,)\s*X010|X010\s*(와|과|,)\s*X009"),
    ("ASKCOS 가 다섯 반응에는 없음",
     r"ASKCOS[^.]{0,80}(다섯|5)\s*반응[^.]{0,30}(않|없)"),
    ("SynthEx 경로 1건 생성",
     r"SynthEx[\s\S]{0,400}?(경로[^.]{0,30}1\s*건|1\s*건[^.]{0,30}경로)"),
    ("SynthEx 503 실패 2건",
     r"503[\s\S]{0,200}?2\s*건|2\s*건[\s\S]{0,200}?503"),
    ("X009 는 개별 반응이지 R005 구성 반응이 아님",
     r"X009[^.]{0,120}(개별|따로|교차 모델)"),
    ("물성 해석: 상태 추정이 잠정적임",
     r"(방법|추정)[^.]{0,60}(갈리|벌어지|뒤집|잠정|불확실)"),
    ("유리 염기와 염 형태 구분", r"유리 염기[\s\S]{0,300}?염\s*(형태|$|의)"),
    ("Solar Pro4 가 본문을 씀", r"Solar Pro4"),
    ("OpenCode 하네스", r"OpenCode"),
]

# 보고서에 남으면 안 되는 서술. Phase 16 에서 고친 것이 되살아나는지 본다.
FORBIDDEN = [
    ("ASKCOS 응답이 X009 하나뿐이라는 옛 서술",
     r"응답을 받은 반응은 X009 하나"),
    ("SynthEx 가 전략 비교까지만 했다는 옛 서술",
     r"전략 비교까지만 (수행|했)"),
    ("X009 를 연구용 경로로 부르는 옛 서술", r"연구용 경로\s*\(?X009"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    secs = {}
    for n in range(1, 14):
        p = os.path.join(SEC, "section_%02d.md" % n)
        secs[n] = io.open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    whole = "\n".join(secs[n] for n in sorted(secs))

    bad = []

    for num, sec, frag in FIGURES:
        pat = r"^!\[그림 %d\..*%s.*\]\(" % (num, re.escape(frag))
        hit = re.search(pat.replace(".*%s.*" % re.escape(frag),
                                    "[^\\]]*"), secs[sec], re.M)
        line = [l for l in secs[sec].split("\n")
                if l.startswith("![그림 %d." % num)]
        if not line:
            bad.append("그림 %d 이 %d절에 없다" % (num, sec))
        elif frag not in line[0]:
            bad.append("그림 %d 의 파일이 다르다 (%s 가 아니다)" % (num, frag))
        elif "{width=11}" not in line[0]:
            bad.append("그림 %d 의 폭이 11 이 아니다" % num)

    for sec, ph in PLACEHOLDERS.items():
        if ph not in secs[sec]:
            bad.append("%d절에 %s 자리표가 없다" % (sec, ph))
    for sec in range(1, 14):
        for s2, ph in PLACEHOLDERS.items():
            if sec != s2 and ph in secs[sec]:
                bad.append("%d절에 %d절용 자리표 %s 가 잘못 들어갔다"
                           % (sec, s2, ph))

    for label, pat in NUMBERS:
        if not re.search(pat, whole):
            bad.append("수치가 사라졌다: %s" % label)
    for label, pat in PHRASES:
        if not re.search(pat, whole, re.S):
            bad.append("서술이 사라졌다: %s" % label)
    for label, pat in FORBIDDEN:
        if re.search(pat, whole, re.S):
            bad.append("고친 옛 서술이 되살아났다: %s" % label)

    if bad:
        print("  문제 %d건" % len(bad))
        for b in bad:
            print("    - %s" % b)
        return 1
    if not a.quiet:
        print("  그림 8장, 자리표 3개, 수치 %d개, 서술 %d개 모두 있고 "
              "되살아난 옛 서술 %d종 없다"
              % (len(NUMBERS), len(PHRASES), len(FORBIDDEN)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
