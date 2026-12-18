#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""미해결 항목과 판정 조건을 대조한다.

두 기록은 세는 것이 다르다.

- `issues_and_fixes.json` 의 '미해결' 은 **작업 항목**이다. Phase 14 를
  하면서 손대지 못했거나 보완에 그친 일을 센다.
- `phase14_summary.json` 의 `verdict_conditions` 는 **판정에 붙은
  조건**이다. 왜 그냥 GO 가 아닌지를 센다.

그래서 수가 다른 것이 정상이다. 한쪽에만 있는 항목도 있다. 이 스크립트는
두 목록을 나란히 놓고, 각 항목이 어떤 성격인지 가른다.

성격을 가르는 것은 '고칠 수 있는가' 를 밝히기 위해서다. 코드 결함이면
고쳐야 하고, 범위 밖이거나 외부 제약이거나 측정된 결과이면 고치는 것이
아니라 적어 두어야 한다. 적용 범위 밖이라는 결과를 실패가 없었던 것처럼
바꾸지 않는다.
"""
import argparse
import io
import json
import os
import time

# 성격 분류. 근거가 되는 기존 기록을 함께 적는다.
KIND = {
    "code_defect": "실제 코드 결함",
    "fixed": "해결된 오류",
    "external": "외부 환경 제약",
    "out_of_scope": "연구 범위에서 제외된 작업",
    "applicability": "데이터·모델 적용 범위의 한계",
    "negative_result": "측정된 부정적 결과",
    "documentation": "기존 문서에 기록이 없는 것",
}

# 미해결 항목의 성격 (issues_and_fixes.json 의 상태·내용에 근거)
OPEN_KIND = {
    "P14-O1": ("applicability",
               "평가 입력과 매니페스트가 이 기계에 없다. 코드가 틀린 것이 "
               "아니라 자료가 없는 것이다. Phase 14 §24 가 모델 추가 "
               "설치를 범위 밖으로 두었다."),
    "P14-O2": ("applicability",
               "USPTO 미세조정 체크포인트가 이 기계에 없다. 같은 이유로 "
               "모델을 새로 받지 않았다."),
    "P14-O3": ("external",
               "ASKCOS 서버가 연결을 거부했다(WinError 10061). 저장소 "
               "코드가 아니라 외부 서비스 쪽이다. 실패를 성공으로 적지 "
               "않고 askcos_status.json 에 그대로 남겼다."),
    "P14-O4": ("fixed",
               "해시 방법을 남기지 않아 다시 계산할 수 없던 문제. 파일별 "
               "해시와 계산 방법을 적은 preserved_files.json 으로 "
               "보완했다. 상태가 '보완함' 인 이유다."),
    "P14-O5": ("out_of_scope",
               "그림 설명과 한계 문구는 사람이 쓴 글이라 물질이 바뀌면 "
               "안 맞을 수 있다. 감추지 않고 고지로 남겼다. 자동 "
               "생성으로 바꾸는 것은 Phase 14 범위 밖이다."),
}

# 판정 조건의 성격 (phase14_summary.json 의 조건 문구에 근거)
COND_KIND = [
    ("external",
     "보고서 그림 2개(F5, F9) 의 파일이 없다. F9 는 Discovery Studio 의 "
     "자동 이미지 저장이 끝내 실패해 사람이 직접 캡처해야 하는 건이고, "
     "Phase 14 §13 이 그 재조사를 금지했다. F5 는 아래 2번과 같은 "
     "이유로 문헌 그림이 없다."),
    ("out_of_scope",
     "이 물질의 문헌 검증을 하지 않았다. 등록부가 앞 물질의 것이라 "
     "§12 에 따라 쓰지 않았고, 새 문헌 조사는 §24 가 범위 밖으로 두었다."),
    ("documentation",
     "Phase 2·3 은 원래부터 요약 문서에 GO 판정을 적지 않았다. 없는 "
     "판정을 지어내지 않았다. 이 물질에서 생긴 문제가 아니라 앞서부터 "
     "있던 기록의 성질이다."),
    ("negative_result",
     "수율 예측 142행이 전부 적용 범위 밖으로 판정됐다. 기술적 구현은 "
     "GO, 유효한 수율 확보는 CONDITIONAL GO 다. 일을 덜 한 것이 아니라 "
     "측정해서 얻은 부정적 결과다."),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    V = os.path.join(a.out_dir, "validation")

    isf = json.load(io.open(os.path.join(V, "issues_and_fixes.json"),
                            encoding="utf-8"))
    summ = json.load(io.open(os.path.join(V, "phase14_summary.json"),
                             encoding="utf-8"))
    opens = isf.get("미해결", [])
    conds = summ.get("verdict_conditions", [])

    open_rows = []
    for x in opens:
        k, why = OPEN_KIND.get(x["id"], (None, ""))
        open_rows.append({
            "id": x["id"],
            "recorded_status": x["상태"],
            "kind": k,
            "kind_label": KIND.get(k),
            "is_code_defect": k == "code_defect",
            "why": why,
            "detail": x["내용"],
        })

    cond_rows = []
    for i, c in enumerate(conds):
        k, why = COND_KIND[i] if i < len(COND_KIND) else (None, "")
        cond_rows.append({
            "n": i + 1,
            "condition": c,
            "kind": k,
            "kind_label": KIND.get(k),
            "is_code_defect": k == "code_defect",
            "why": why,
        })

    tally = {}
    for r in open_rows + cond_rows:
        tally[r["kind_label"]] = tally.get(r["kind_label"], 0) + 1

    doc = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "phase": "Phase 15 - 미해결 항목과 판정 조건 대조",
        "why_the_counts_differ": (
            "두 기록은 세는 대상이 다르다. issues_and_fixes.json 의 "
            "'미해결' %d건은 **작업 항목**으로, Phase 14 를 하면서 "
            "손대지 못했거나 보완에 그친 일을 센다. "
            "phase14_summary.json 의 verdict_conditions %d건은 "
            "**판정에 붙은 조건**으로, 왜 그냥 GO 가 아닌지를 센다. "
            "그래서 수가 다르고, 한쪽에만 있는 항목도 있다."
            % (len(opens), len(conds))),
        "overlap": [
            {"open_item": "P14-O5",
             "condition": 1,
             "relation": ("둘 다 그림 설명·문구가 앞 물질 기준이라는 "
                          "같은 뿌리를 가리킨다. 다만 조건 1 은 '그림 "
                          "파일이 없다' 는 결과이고, P14-O5 는 '설명 "
                          "글이 앞 물질 것이다' 는 원인 쪽이다.")},
            {"open_item": "P14-O1, P14-O2",
             "condition": 4,
             "relation": ("수율 쪽으로 이어진다. 조건 4 는 돌린 "
                          "결과가 적용 범위 밖이라는 판정이고, "
                          "O1·O2 는 더 돌려 볼 자료·체크포인트가 이 "
                          "기계에 없다는 사실이다.")},
            {"open_item": "P14-O3",
             "condition": None,
             "relation": ("ASKCOS 실패는 판정 조건에 들어가지 않았다. "
                          "핵심 단계가 결과 파일을 남겼는지를 기준으로 "
                          "삼았고, 이 단계는 실패를 실패로 기록했기 "
                          "때문이다. 숨긴 것이 아니라 세는 칸이 다르다.")},
        ],
        "code_defects_remaining": sum(
            1 for r in open_rows + cond_rows if r["is_code_defect"]),
        "code_defects_fixed_in_phase14": (isf.get("요약", {})
                                          .get("고친 범용 결함")),
        "tally_by_kind": tally,
        "open_items": open_rows,
        "verdict_conditions": cond_rows,
        "conclusion": None,   # 아래에서 채운다
    }
    n = doc["code_defects_remaining"]
    doc["conclusion"] = (
        "남은 항목 %d건 가운데 **실제 코드 결함은 %d건**이다. "
        "나머지는 외부 환경 제약, 연구 범위에서 뺀 작업, 모델 적용 범위의 "
        "한계, 측정된 부정적 결과, 그리고 앞서부터 있던 기록의 성질이다. "
        "Phase 14 에서 찾은 범용 코드 결함 %s건은 모두 고쳤다. "
        "적용 범위 밖이라는 결과를 실패가 없었던 것처럼 바꾸지 않았고, "
        "기록을 고쳐 GO 로 만들지도 않았다."
        % (len(open_rows) + len(cond_rows), n,
           doc["code_defects_fixed_in_phase14"]))

    p = os.path.join(V, "open_items_reconciliation.json")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("미해결 %d건 + 판정 조건 %d건 = %d건 분류"
          % (len(open_rows), len(cond_rows),
             len(open_rows) + len(cond_rows)))
    for k, v in sorted(tally.items(), key=lambda x: -x[1]):
        print("  %-22s %d건" % (k, v))
    print("  실제 코드 결함: %d건" % n)
    print("기록: %s" % p)


if __name__ == "__main__":
    main()
