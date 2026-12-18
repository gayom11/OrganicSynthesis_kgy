# -*- coding: utf-8 -*-
"""폴더의 파일별 SHA-256 을 적는다. 검증 방법을 파일 안에 함께 남긴다.

왜 있나: Phase 14 를 시작하며 적어 둔 baseline_integrity.json 은 폴더마다
트리 해시 한 개만 담았고, 그 해시를 어떻게 계산했는지는 남기지 않았다.
그래서 나중에 똑같이 다시 계산할 수 없었다. 파일 수와 바이트 합계는 맞는데
해시만 달라서 '바뀐 것처럼' 보였다. 파일별로 적어 두면 무엇이 바뀌었는지
바로 집어낼 수 있다.
"""

import hashlib
import io
import json
import os
import sys

METHOD = ("각 파일을 SHA-256 으로 따로 해싱한다. 경로는 폴더 기준 상대 "
          "경로이며 구분자는 '/' 로 적는다. __pycache__ 와 .pyc 는 뺀다.")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(root):
    out = {}
    total = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            if f.endswith(".pyc"):
                continue
            p = os.path.join(base, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            out[rel] = sha256(p)
            total += os.path.getsize(p)
    return {"files": len(out), "bytes": total, "hashes": out}


def main(argv):
    if len(argv) < 3:
        sys.stderr.write("사용법: hash_tree.py <출력.json> <폴더> [<폴더>...]\n")
        return 2
    out_path, roots = argv[1], argv[2:]
    doc = {"method": METHOD, "trees": {}}
    for r in roots:
        if not os.path.isdir(r):
            sys.stderr.write("폴더가 없다: %s\n" % r)
            return 2
        doc["trees"][r.replace(os.sep, "/")] = snapshot(r)
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    for r, t in doc["trees"].items():
        print("%-44s 파일 %d개, %d 바이트" % (r[:44], t["files"], t["bytes"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
