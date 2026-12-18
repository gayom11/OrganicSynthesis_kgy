"""앞 단계의 원본 파일과 교수님 예제가 그대로인지 확인한다.

기록해 둔 해시와 지금 파일의 해시를 맞춰 본다.
Phase 8 과 Phase 9 의 원본은 이번 단계에서 바뀌면 안 된다.
결과 파일을 보고서 숫자에 맞추어 고치는 일은 하지 않는다.
"""

import argparse
import hashlib
import io
import json
import os
import sys

DEFAULT_RESULTS_REL = "results/vortioxetine_full"

# 이번 단계에서 바뀌면 안 되는 묶음. 결과 폴더 아래의 상대 경로로 적는다.
# 물질 이름을 여기 적지 않는다. --results-dir 로 받는다.
FROZEN_IN_RESULTS = [
    ("phase8_raw", "physicochemical_properties/raw"),
    ("phase8_parsed", "physicochemical_properties/parsed"),
    ("phase8_smoke", "physicochemical_properties/smoke_test"),
    ("phase9_structures", "structure_visualization/structures"),
    ("phase9_analysis", "structure_visualization/analysis"),
    # 사용자가 캡처한 3D 화면 이미지. 손으로 각도를 잡은 것이라 다시
    # 만들 수 없다. 바뀌면 안 된다.
    ("phase9_screenshots", "structure_visualization/screenshots"),
    ("phase7_raw_outputs", "quantum_chemistry/raw_outputs"),
]

# 결과 폴더 밖에 있는, 저장소 어디서나 같은 묶음
FROZEN_OUTSIDE = [
    ("professor_example", "ai_synthesis_final_project_example"),
]


def frozen_groups(results_rel):
    """검사할 묶음 목록을 만든다."""
    rel = results_rel.replace("\\", "/").rstrip("/")
    return ([(name, rel + "/" + sub) for name, sub in FROZEN_IN_RESULTS]
            + list(FROZEN_OUTSIDE))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(root, rel_dir):
    out = {}
    base = os.path.join(root, rel_dir.replace("/", os.sep))
    if not os.path.isdir(base):
        return out
    for cur, _dirs, files in os.walk(base):
        for name in sorted(files):
            full = os.path.join(cur, name)
            rel = os.path.relpath(full, root).replace("\\", "/")
            out[rel] = sha256(full)
    return out


def compare(old, new):
    same = sorted(set(old) & set(new))
    identical = [p for p in same if old[p] == new[p]]
    modified = [p for p in same if old[p] != new[p]]
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    return identical, modified, added, removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--baseline", required=True,
                    help="기록해 둔 해시 파일. 없으면 지금 상태를 기록한다.")
    ap.add_argument("--record", action="store_true",
                    help="비교하지 않고 지금 상태를 기록만 한다.")
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL,
                    help="결과 폴더. 다른 물질은 그 물질의 폴더를 준다")
    args = ap.parse_args()
    root = args.root

    now = {name: snapshot(root, rel)
           for name, rel in frozen_groups(args.results_dir)}
    total = sum(len(v) for v in now.values())

    if args.record or not os.path.isfile(args.baseline):
        os.makedirs(os.path.dirname(args.baseline) or ".", exist_ok=True)
        with io.open(args.baseline, "w", encoding="utf-8") as fh:
            json.dump({"purpose": "Phase 10 이후 바뀌면 안 되는 원본의 해시",
                       "groups": now}, fh, ensure_ascii=False, indent=1)
        print("기준 해시를 기록했다: 묶음 %d개, 파일 %d개"
              % (len(now), total))
        for name in now:
            print("  %-22s %d개" % (name, len(now[name])))
        return 0

    with io.open(args.baseline, encoding="utf-8") as fh:
        base = json.load(fh)["groups"]

    bad = 0
    print("원본 무결성 확인: 묶음 %d개, 파일 %d개" % (len(now), total))
    for name in sorted(now):
        ident, mod, add, rem = compare(base.get(name, {}), now[name])
        flag = "그대로" if not (mod or rem) else "바뀜"
        print("  %-22s 동일 %3d / 변경 %d / 추가 %d / 삭제 %d  %s"
              % (name, len(ident), len(mod), len(add), len(rem), flag))
        for p in mod:
            print("      변경: %s" % p)
            bad += 1
        for p in rem:
            print("      삭제: %s" % p)
            bad += 1
    if bad:
        print("바뀌면 안 되는 파일 %d개가 바뀌었다." % bad)
    else:
        print("바뀌면 안 되는 파일은 모두 그대로다.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
