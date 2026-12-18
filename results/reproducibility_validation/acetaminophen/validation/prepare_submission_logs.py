#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""재현성 검증에 쓰인 실행 로그를 제출용으로 골라 옮긴다.

원본 `logs/` 는 건드리지 않는다. 원본에는 로컬 사용자명과 소속 대학명이
경로로 박혀 있어 그대로 공개 저장소에 올릴 수 없다. 그래서 사본을 만들고
**경로의 그 부분만** 자리표로 바꾼다.

바꾸는 것은 경로뿐이다. 명령에 넘긴 인자, 표준 출력, 오류 메시지, 종료
코드는 한 글자도 손대지 않는다. 즉 '무엇을 어떤 인자로 돌려 무슨 결과가
나왔는가' 는 그대로 남는다.

무엇을 무엇으로 바꿨는지는 결과 매니페스트에 규칙으로 적는다. 원본과
사본의 SHA-256 을 둘 다 남기므로 사람이 직접 대조할 수 있다.

  python prepare_submission_logs.py --root <저장소> --out-dir <결과폴더>
"""
import argparse
import hashlib
import io
import json
import os
import re
import time

# (설명, 정규식, 바꿀 자리표) — 긴 경로부터 먼저 바꾼다.
RULES = [
    ("프로젝트 폴더 (사용자명·대학명 포함)",
     r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+OneDrive[^\\/]*[\\/]+[^\\/]*"
     r"[\\/]+organic_synthesis_kgy",
     "<PROJECT_ROOT>"),
    ("프로젝트 폴더 (POSIX 표기)",
     r"/[a-z]/Users/[^/]+/OneDrive[^/]*/[^/]*/organic_synthesis_kgy",
     "<PROJECT_ROOT>"),
    ("Python 환경",
     r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+AppData[\\/]+Local[\\/]+"
     r"micromamba[\\/]+envs[\\/]+([A-Za-z0-9_]+)",
     "<PYTHON_ENV:\\1>"),
    ("외부 자료 폴더",
     r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+AppData[\\/]+Local[\\/]+"
     r"organic_synthesis_kgy",
     "<ORGSYN_DATA>"),
    ("남은 사용자 폴더",
     r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"]+", "<HOME>"),
    ("남은 사용자 폴더 (POSIX 표기)",
     r"/[a-z]/Users/[^/\s\"]+", "<HOME>"),
]
# 치환 뒤에도 남으면 안 되는 것
FORBIDDEN = [("로컬 사용자명", r"KKY"),
             ("소속 대학명", r"덕성여자대학교"),
             ("Google API 키", r"AIza[0-9A-Za-z_\-]{35}"),
             ("sk-/up- 키", r"\b(sk|up)-[A-Za-z0-9]{20,}"),
             # 메일 주소는 여기에 적지 않는다. 적어 두면 이 파일 자체가
             # 주소를 퍼뜨리게 된다. 대신 주소 모양을 찾되, 커밋에 쓰는
             # noreply 주소만 지나가게 둔다.
             ("메일 주소",
              r"\b[A-Za-z0-9._%%+-]+@(?!users\.noreply\.github\.com)"
              r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sanitize(text):
    n = 0
    for _, pat, repl in RULES:
        text, k = re.subn(pat, repl, text)
        n += k
    return text, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--sub-dir", default="submission_logs")
    a = ap.parse_args()

    V = os.path.join(a.out_dir, "validation")
    em = json.load(io.open(os.path.join(V, "execution_manifest.json"),
                           encoding="utf-8"))
    wanted = sorted({x["log"] for x in em["invocations"]})
    dest = os.path.join(a.out_dir, a.sub_dir)
    os.makedirs(dest, exist_ok=True)

    entries, excluded = [], []
    subs = 0
    for rel in wanted:
        src = os.path.join(a.root, rel)
        if not os.path.isfile(src):
            # 없는 파일을 있는 것처럼 적지 않는다.
            excluded.append({"log": rel, "reason": "파일이 없다",
                             "note": "원본 기록은 그대로 두고 없다고 적는다"})
            continue
        raw = io.open(src, "rb").read()
        text = raw.decode("utf-8", errors="replace")
        clean, k = sanitize(text)
        subs += k
        left = [name for name, pat in FORBIDDEN if re.search(pat, clean)]
        if left:
            # 치환으로 지워지지 않는 것이 남으면 올리지 않는다.
            excluded.append({"log": rel,
                             "reason": "치환 뒤에도 공개하면 안 되는 내용이 남음",
                             "what_remains": left})
            continue
        name = os.path.basename(rel)
        out = os.path.join(dest, name)
        with io.open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(clean)
        entries.append({
            "original": rel,
            "submitted": (a.sub_dir + "/" + name),
            "original_sha256": sha_bytes(raw),
            "submitted_sha256": sha_bytes(clean.encode("utf-8")),
            "original_bytes": len(raw),
            "submitted_bytes": len(clean.encode("utf-8")),
            "substitutions": k,
        })

    doc = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "phase": "Phase 15 - 제출용 실행 로그",
        "purpose": ("execution_manifest.json 이 실행 근거로 가리키는 로그를 "
                    "저장소에 함께 올리기 위한 사본이다. 원본 logs/ 는 "
                    ".gitignore 로 제외되므로 이 폴더가 공개되는 유일한 "
                    "실행 기록이다."),
        "what_changed": ("경로에 든 로컬 사용자명과 소속 대학명만 자리표로 "
                         "바꿨다. 명령 인자, 표준 출력, 오류 메시지, 종료 "
                         "코드는 손대지 않았다. 원본과 사본의 SHA-256 을 "
                         "둘 다 적어 두었으니 직접 대조할 수 있다."),
        "what_did_not_change": ("원본 logs/ 와 execution_manifest.json 은 "
                                "그대로다. 원본 매니페스트의 log 경로를 "
                                "고쳐 쓰지 않았다."),
        "substitution_rules": [{"what": w, "pattern": p, "replaced_with": r}
                               for w, p, r in RULES],
        "forbidden_after_substitution": [w for w, _ in FORBIDDEN],
        "referenced": len(wanted),
        "submitted": len(entries),
        "excluded": len(excluded),
        "total_substitutions": subs,
        "submitted_bytes": sum(e["submitted_bytes"] for e in entries),
        "logs": entries,
        "excluded_logs": excluded,
    }
    p = os.path.join(V, "submission_logs_manifest.json")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("가리킨 로그 %d개 → 제출 %d개 / 제외 %d개"
          % (len(wanted), len(entries), len(excluded)))
    print("치환 %d곳, 제출 크기 %.1f KB"
          % (subs, doc["submitted_bytes"] / 1024))
    for e in excluded:
        print("  제외: %s — %s" % (e["log"], e["reason"]))
    print("기록: %s" % p)


if __name__ == "__main__":
    main()
