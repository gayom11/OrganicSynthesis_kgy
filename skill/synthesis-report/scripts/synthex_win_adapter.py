# -*- coding: utf-8 -*-
"""SynthEx 를 Windows 에서 실행하기 위한 외부 어댑터.

공식 SynthEx 코드를 수정하지 않는다 (Phase 6 §14). 대신 실행 직전에
``pathlib.Path.write_text`` 의 줄바꿈 처리만 바로잡는다.

왜 필요한가
-----------
``src/synthex/artifacts.py`` 의 ``write_checkpoint`` 는 다음과 같이 동작한다.

    text   = json.dumps(...) + "\\n"
    digest = sha256(text.encode())      # "\\n" 기준으로 계산
    path.write_text(text)               # Windows 에서 "\\r\\n" 으로 저장

그리고 ``read_checkpoint`` 는 ``digest_file()`` 로 파일을 **바이너리** 로 읽어
다이제스트를 비교한다. Windows 의 기본 줄바꿈 변환 때문에 저장된 바이트가
``\\r\\n`` 이 되어, 같은 내용인데도 다이제스트가 어긋난다.

실측으로 확인한 값 (demo/run_demo.py 실행 결과):

    디스크 바이트 그대로 : f52704c4b09258223168...
    CRLF -> LF 변환 후   : 7f62c2cb943e20ee4d3e...
    manifest 기대값      : 7f62c2cb943e20ee4d3e...

즉 기대값은 LF 기준이 맞고, 디스크 저장만 CRLF 로 어긋난다.

이 어댑터는 ``newline`` 을 명시하지 않은 ``write_text`` 호출에 한해
``newline="\\n"`` 을 넣어준다. 명시한 호출은 건드리지 않는다. 파일 내용 자체는
바꾸지 않으며, macOS/Linux 에서 공식 코드가 만드는 바이트와 같아진다.

사용법
------
    python synthex_win_adapter.py -- <synthex CLI 인자...>
    python synthex_win_adapter.py --demo [-- <run_demo.py 인자...>]
"""
from __future__ import annotations

import pathlib
import runpy
import sys

_ORIGINAL_WRITE_TEXT = pathlib.Path.write_text
_PATCHED = False


def _write_text_lf(self, data, encoding=None, errors=None, newline=None):
    """newline 을 지정하지 않은 호출에만 LF 를 강제한다."""
    if newline is None:
        newline = "\n"
    return _ORIGINAL_WRITE_TEXT(self, data, encoding=encoding, errors=errors,
                                newline=newline)


def apply_patch():
    """줄바꿈 패치를 적용한다. 이미 적용했으면 아무것도 하지 않는다."""
    global _PATCHED
    if _PATCHED:
        return False
    if sys.platform != "win32":
        # 다른 플랫폼에서는 원래 동작이 이미 LF 이므로 건드리지 않는다.
        _PATCHED = True
        return False
    pathlib.Path.write_text = _write_text_lf
    _PATCHED = True
    return True


def describe():
    """어댑터가 무엇을 바꿨는지 기록용으로 돌려준다."""
    return {
        "adapter": "synthex_win_adapter",
        "upstream_modified": False,
        "target": "pathlib.Path.write_text",
        "change": "newline 미지정 호출에 newline='\\n' 적용",
        "reason": ("artifacts.py 가 LF 기준으로 sha256 을 계산한 뒤 write_text 로 "
                   "저장하는데, Windows 기본 변환이 CRLF 로 바꿔 다이제스트가 "
                   "어긋난다. read_checkpoint 는 파일을 바이너리로 읽어 비교한다."),
        "affects_file_content": False,
        "platform_applied": sys.platform == "win32",
        "upstream_reference": "src/synthex/artifacts.py write_checkpoint / digest_file",
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    applied = apply_patch()
    demo = False
    if argv and argv[0] == "--demo":
        demo = True
        argv = argv[1:]
    if argv and argv[0] == "--":
        argv = argv[1:]

    if demo:
        repo = pathlib.Path(__file__).resolve()
        # 저장소 경로는 인자로 받는다. 하드코딩하지 않는다.
        if not argv:
            raise SystemExit("사용법: --demo <repo_root> [run_demo.py 인자...]")
        root = pathlib.Path(argv[0])
        sys.argv = [str(root / "demo" / "run_demo.py")] + argv[1:]
        sys.stderr.write("[adapter] 줄바꿈 패치 적용=%s\n" % applied)
        runpy.run_path(str(root / "demo" / "run_demo.py"), run_name="__main__")
        return 0

    from synthex.cli import main as cli_main
    sys.argv = ["synthex"] + argv
    sys.stderr.write("[adapter] 줄바꿈 패치 적용=%s\n" % applied)
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
