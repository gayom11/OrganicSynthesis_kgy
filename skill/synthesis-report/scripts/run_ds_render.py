"""Discovery Studio Visualizer 클라이언트를 조작해 3D 이미지를 저장한다.

확인한 제약:
  - SaveImage 는 클라이언트 안에서만 동작한다 (헤드리스 perl 에서는 실패).
  - 스크립트가 직접 연 문서는 화면에 그려지지 않아 SaveImage 가 조용히 실패한다.
    그래서 분자 파일을 먼저 File > Open 으로 열어 보이는 창을 만든 뒤,
    같은 방식으로 ds_render.pl 을 열어 그 문서를 저장한다.
  - 메뉴 조작은 UI Automation 으로, 파일 대화상자는 Win32 로 다룬다.
    UIA 의 Invoke 는 모달 대화상자에서 멈추므로 별도 프로세스로 돌린다.
  - 창 제목은 열린 문서에 따라 바뀌므로 창을 클래스 이름으로 찾는다.

물질에 특화된 값을 담지 않는다. 대상은 작업 지시 파일에서 읽는다.
"""

import argparse
import ctypes as C
import ctypes.wintypes as W
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import win32_gui as G  # noqa: E402

u32 = C.windll.user32
EnumProc = C.WINFUNCTYPE(C.c_bool, W.HWND, W.LPARAM)
DIALOG_CLASS = "#32770"


def find_dialog(pid, title="Open"):
    out = []

    def cb(h, _l):
        p = W.DWORD()
        u32.GetWindowThreadProcessId(h, C.byref(p))
        if p.value == pid and u32.IsWindowVisible(h):
            cn = C.create_unicode_buffer(256)
            u32.GetClassNameW(h, cn, 256)
            t = C.create_unicode_buffer(512)
            u32.GetWindowTextW(h, t, 512)
            if cn.value == DIALOG_CLASS and title in t.value:
                out.append(h)
        return True

    u32.EnumWindows(EnumProc(cb), 0)
    return out[0] if out else None


def clear_modals(pid, ps_script):
    """남은 오류 대화상자를 닫는다.

    오류 대화상자가 떠 있으면 메인 창이 비활성이 되어 메뉴 조작이 전부 막힌다.
    """
    if not ps_script or not os.path.isfile(ps_script):
        return
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", ps_script, "-DsPid", str(pid)],
                       capture_output=True, text=True, errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        pass


def ds_open_file(pid, path, ps_script, attempts=3, wait=30):
    """File > Open 으로 파일 하나를 연다. 성공하면 True."""
    for attempt in range(1, attempts + 1):
        proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", ps_script, "-DsPid", str(pid)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dlg = None
        deadline = time.time() + wait
        while time.time() < deadline:
            dlg = find_dialog(pid)
            if dlg:
                break
            time.sleep(0.4)
        if dlg is None:
            G.kill_quietly(proc)
            print("      대화상자가 열리지 않았다 (시도 %d/%d)" % (attempt, attempts))
            time.sleep(2)
            continue
        ok = G.submit_file_dialog(dlg, path, timeout=25)
        G.kill_quietly(proc)
        if ok:
            return True
        print("      경로 제출 실패 (시도 %d/%d)" % (attempt, attempts))
        time.sleep(2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--work-dir", required=True, help="ASCII 전용 작업 폴더")
    ap.add_argument("--ps-open", required=True, help="ds_open.ps1 경로")
    ap.add_argument("--ps-clear", default="", help="ds_clear_modals.ps1 경로")
    ap.add_argument("--kinds", default="ball_and_stick,surface")
    ap.add_argument("--settle", type=float, default=8.0)
    args = ap.parse_args()

    job_path = os.path.join(args.work_dir, "ds_render_job.json")
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    out_dir = job["output_dir"]
    os.makedirs(out_dir, exist_ok=True)
    script = os.path.join(args.work_dir, "ds_render.pl")

    results = []
    for kind in [k.strip() for k in args.kinds.split(",") if k.strip()]:
        for mol in job["molecules"]:
            mid = mol["molecule_id"]
            print("  %s / %s" % (mid, kind))
            job["only_kind"] = kind
            with open(job_path, "w", encoding="utf-8") as fh:
                json.dump(job, fh, indent=1, ensure_ascii=False)

            log = os.path.join(out_dir, "ds_render_log_%s_%s.json" % (mid, kind))
            img = os.path.join(out_dir, "%s_%s.png" % (mid, kind))
            for p in (log, img):
                if os.path.isfile(p):
                    os.remove(p)

            clear_modals(args.pid, args.ps_clear)
            if not ds_open_file(args.pid, mol["file"].replace("/", "\\"), args.ps_open):
                results.append({"molecule_id": mid, "kind": kind,
                                "status": "molecule_open_failed"})
                continue
            time.sleep(args.settle)

            clear_modals(args.pid, args.ps_clear)
            if not ds_open_file(args.pid, script.replace("/", "\\"), args.ps_open):
                results.append({"molecule_id": mid, "kind": kind,
                                "status": "script_open_failed"})
                continue

            deadline = time.time() + 40
            while time.time() < deadline and not os.path.isfile(log):
                time.sleep(0.5)

            rec = {"molecule_id": mid, "kind": kind}
            if os.path.isfile(log):
                with open(log, encoding="utf-8") as fh:
                    rec.update(json.load(fh))
                rec["status"] = "saved" if rec.get("bytes") else "image_not_written"
            else:
                rec["status"] = "no_log"
            size = rec.get("bytes") or 0
            print("     -> %s (%d bytes)" % (rec["status"], size))
            results.append(rec)

    summary = os.path.join(out_dir, "render_results.json")
    with open(summary, "w", encoding="utf-8") as fh:
        json.dump({"results": results,
                   "saved": sum(1 for r in results if r["status"] == "saved"),
                   "total": len(results)}, fh, ensure_ascii=False, indent=1)
    saved = sum(1 for r in results if r["status"] == "saved")
    print("저장 성공 %d / 시도 %d  -> %s" % (saved, len(results), summary))
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
