# -*- coding: utf-8 -*-
"""SKILL.md 의 규칙을 뽑아 분류하고 중복과 충돌을 찾는다.

규칙을 지우기 전에 무엇이 있는지부터 센다. 최적화 뒤에도 각 규칙의 의미가
남아 있는지 대조표로 확인한다.

사용법:
  python audit_skill_rules.py --skill <SKILL.md> --out <폴더> [--after <새 SKILL.md>]

--after 를 주면 최적화 전후를 대조해 사라진 규칙을 찾는다.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import unicodedata

# 규칙이 다루는 주제. 같은 주제의 규칙이 여러 절에 흩어져 있으면 중복 후보다.
TOPICS = [
    ("미실행_결과_생성", r"돌리지\s*않은|실행하지\s*않은|만들어\s*적지|"
                        r"지어내|지어낸|조작하지|만들지\s*않는다"),
    ("실제_도구_표시", r"actual_tool|실제\s*도구|대체\s*(그림|도구)"),
    ("예측값과_실험값_구분", r"실험(으로|값|\s*측정)|측정값|실측|문헌\s*수율"),
    ("수율_적용_판정", r"수율|산출율|적용\s*범위|accepted_yield"),
    ("결측값_처리", r"0\s*으?로\s*채우|null|not_available|not_run|"
                   r"not_applicable|빈\s*칸|결측"),
    ("물질_하드코딩", r"하드코딩|특정\s*물질|다른\s*물질|보티옥세틴"),
    ("경로_처리", r"한글\s*경로|ASCII|공백이\s*(포함|있)|경로"),
    ("원본_보존", r"원본|보존|바꾸지\s*않는다|덮어쓰|해시"),
    ("비밀값", r"API\s*키|비밀|토큰|\.env|자격\s*증명"),
    ("순위_판정_변경", r"순위|등급|가중치|MCDA|재평가|점수로\s*더"),
    ("모델_점수_오독", r"점수|score|확률|probability|gap|HOMO|LUMO"),
    ("염_입체_구분", r"염|free\s*base|유리\s*염기|입체|stereo|양성자화"),
    ("단위_표기", r"단위|켈빈|섭씨|°C|kcal|mmHg"),
    ("출처_추적", r"출처|근거|추적|source|인용|DOI|특허"),
    ("실행_성공_구분", r"설치|실행\s*성공|유효\s*결과|종료\s*코드|완료했다|"
                      r"성공으로\s*(표시|기록|쓰지)|일부\s*단계"),
    ("결과_조작_금지", r"고치지\s*않는다|지우지\s*않는다|숨기지|빼지\s*않는다|"
                      r"감추|분모|누락시키"),
    ("단정_금지", r"단정하지|확정된|가능하다고\s*쓰지|주장하지|"
                 r"일반화|확대\s*해석|supported|confirmed|"
                 r"experimentally_validated"),
    ("보고서_작성_주체", r"Solar\s*Pro4|보고서를\s*(쓰지|대신)|본문을\s*(미리|대신)"),
    ("공식코드_라이선스", r"공식\s*(모델\s*)?코드|라이선스|어댑터|자산|수정하지"),
    ("오류_분류", r"서비스\s*오류|할당량|인증\s*실패|503|재시도|분류하지"),
    ("원문_확인", r"원문|읽었다고|초록만|전문"),
    # 서로 다른 물리량을 같은 것으로 쓰는 실수. 이 분야에서 가장 흔하다.
    ("물리량_혼동_금지", r"혼동하지|섞[어지]|같은\s*것으로|직접\s*비교|"
                        r"생성열|엔탈피|Gibbs|전하|표면|log\s*Kow|log\s*D|"
                        r"증류|끓는점|녹는점|atom\s*map|메커니즘"),
    ("원시출력과_채택값", r"원시\s*출력|채택|출력하지\s*않은|만들어\s*채우"),
    ("자동화_가능범위", r"명령줄|API\s*를\s*만들어|GUI|자동화|사용자\s*조작"),
]

SEC = re.compile(r"^(#{2,6})\s+(.*)$")
NUM = re.compile(r"^(\d+)\.\s+(.*)$")


def norm(text):
    """비교용으로 문장을 단순화한다. 표기 차이로 중복을 놓치지 않게."""
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"[^0-9a-z가-힣]+", " ", t)
    return " ".join(t.split())


def topics_of(text):
    return [name for name, pat in TOPICS if re.search(pat, text)]


def extract(path):
    """번호가 붙은 규칙을 절 정보와 함께 뽑는다."""
    lines = io.open(path, encoding="utf-8").read().splitlines()
    section = None
    rules = []
    pending = None
    for i, line in enumerate(lines, 1):
        m = SEC.match(line)
        if m:
            section = m.group(2)
            pending = None
            continue
        m = NUM.match(line)
        if m:
            pending = {
                "number": int(m.group(1)),
                "line": i,
                "section": section,
                "text": m.group(2).strip(),
                "is_prohibition": bool(section and "금지" in section),
            }
            rules.append(pending)
            continue
        # 들여쓴 줄은 바로 앞 규칙의 이어지는 설명이다
        if pending and line.startswith("    ") and line.strip():
            pending["text"] += " " + line.strip()
        elif not line.strip():
            pending = None
    for r in rules:
        r["topics"] = topics_of(r["text"])
        r["norm"] = norm(r["text"])
    return rules, lines


def jaccard(a, b):
    sa, sb = set(a.split()), set(b.split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / float(len(sa | sb))


def find_duplicates(rules, threshold=0.55):
    """문장이 비슷한 규칙 쌍을 찾는다. 같은 뜻을 다르게 적은 것들이다."""
    dups = []
    for i in range(len(rules)):
        for j in range(i + 1, len(rules)):
            a, b = rules[i], rules[j]
            score = jaccard(a["norm"], b["norm"])
            shared = set(a["topics"]) & set(b["topics"])
            if score >= threshold or (shared and score >= 0.40):
                dups.append({
                    "a_number": a["number"], "a_section": a["section"],
                    "a_text": a["text"][:110],
                    "b_number": b["number"], "b_section": b["section"],
                    "b_text": b["text"][:110],
                    "similarity": round(score, 3),
                    "shared_topics": sorted(shared),
                })
    return sorted(dups, key=lambda d: -d["similarity"])


def enforcement(rule, root):
    """이 규칙을 무엇이 지키게 하는가: 코드, 자동 검사, 모델 지침."""
    text = rule["text"]
    by = []
    if re.search(r"not_available|not_run|not_applicable|null|0\s*으?로\s*채우",
                 text):
        by.append("code")           # 통합 스크립트가 상태값을 직접 기록한다
    if re.search(r"수율|실험|문헌|단위|경로\s*수|반응\s*수|실측|추정", text):
        by.append("checker")        # check_numbers.py 가 문장을 검사한다
    if re.search(r"actual_tool|출처|해시|원본", text):
        by.append("code")
        by.append("checker")
    if not by:
        by.append("model_instruction")
    return sorted(set(by))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--after")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    rules, lines = extract(a.skill)
    raw = open(a.skill, "rb").read()
    prohibitions = [r for r in rules if r["is_prohibition"]]

    sections = [l[3:] for l in lines if l.startswith("## ")]
    audit = {
        "skill_path": a.skill.replace("\\", "/"),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "lines": len(lines),
        "characters": len(raw.decode("utf-8")),
        "utf8_bytes": len(raw),
        "sections": len(sections),
        "section_titles": sections,
        "numbered_items": len(rules),
        "prohibitions": len(prohibitions),
        "prohibition_sections": sorted({r["section"] for r in prohibitions}),
        "rules": [{k: v for k, v in r.items() if k != "norm"} for r in rules],
    }
    for r in audit["rules"]:
        src = next(x for x in rules if x["number"] == r["number"]
                   and x["line"] == r["line"])
        r["enforced_by"] = enforcement(src, a.root)

    dups = find_duplicates(prohibitions)
    by_topic = {}
    for r in prohibitions:
        for t in r["topics"]:
            by_topic.setdefault(t, []).append(r["number"])
    conflicts = {
        "principle": "같은 뜻의 규칙이 여러 절에 흩어져 있으면 지키기 어렵다. "
                     "합치되 뜻을 잃지 않는다.",
        "duplicate_pairs": len(dups),
        "pairs": dups[:80],
        "prohibitions_by_topic": {k: sorted(v)
                                  for k, v in sorted(by_topic.items())},
        "topics_spanning_many_sections": sorted(
            t for t, nums in by_topic.items()
            if len({next(r["section"] for r in prohibitions
                         if r["number"] == n) for n in nums}) >= 3),
        "untagged_prohibitions": [r["number"] for r in prohibitions
                                  if not r["topics"]],
    }

    with io.open(os.path.join(a.out, "skill_rule_audit.json"), "w",
                 encoding="utf-8") as fh:
        json.dump(audit, fh, ensure_ascii=False, indent=1)
    with io.open(os.path.join(a.out, "skill_conflict_summary.json"), "w",
                 encoding="utf-8") as fh:
        json.dump(conflicts, fh, ensure_ascii=False, indent=1)

    # 대조표: 최적화 뒤에 각 규칙이 어디로 갔는지 적는다.
    after_rules = []
    if a.after and os.path.isfile(a.after):
        after_rules, _ = extract(a.after)
    path = os.path.join(a.out, "rule_mapping.csv")
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["old_number", "old_section", "old_line", "topics",
                    "enforced_by", "text", "status_after", "new_location",
                    "best_match_similarity", "new_rule_text"])
        for r in rules:
            status, where, sim = "pending", "", ""
            if after_rules:
                # 규칙을 합쳤으므로 1:1 문장 유사도만으로는 못 찾는다.
                # 주제가 같으면 문장이 덜 비슷해도 같은 규칙으로 본다.
                def score(x):
                    base = jaccard(r["norm"], x["norm"])
                    shared = set(r["topics"]) & set(x["topics"])
                    return base + (0.25 if shared else 0.0)

                best = max(after_rules, key=score)
                sim = round(jaccard(r["norm"], best["norm"]), 3)
                shared = sorted(set(r["topics"]) & set(best["topics"]))
                where = "%s #%d" % (best["section"], best["number"])
                if sim >= 0.45 or (shared and sim >= 0.22):
                    status = "kept"
                elif shared:
                    status = "kept_merged"   # 주제는 같고 문장은 합쳐졌다
                else:
                    status, where = "review", where
            w.writerow([r["number"], r["section"], r["line"],
                        "|".join(r["topics"]),
                        "|".join(enforcement(r, a.root)),
                        r["text"][:300], status, where, sim,
                        (best["text"][:200] if after_rules else "")])

    print("규칙 %d개 (금지 %d개), 절 %d개"
          % (len(rules), len(prohibitions), len(sections)))
    print("중복 후보 쌍 %d개" % len(dups))
    print("여러 절에 걸친 주제: %s"
          % ", ".join(conflicts["topics_spanning_many_sections"]) or "없음")
    print("주제가 안 붙은 금지 사항: %s"
          % (conflicts["untagged_prohibitions"] or "없음"))
    print("기록: %s" % a.out)


if __name__ == "__main__":
    main()
