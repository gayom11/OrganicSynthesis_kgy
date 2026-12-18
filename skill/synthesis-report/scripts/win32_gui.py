"""고전 Win32 GUI 프로그램을 공식 메뉴·대화상자 경유로 조작하는 최소 도우미.

이 모듈은 특정 물질이나 특정 프로그램에 묶이지 않는다.
EPI Suite 처럼 CLI 가 없고 GUI 만 제공하는 공식 프로그램의
"공식적으로 지원되는 일괄 입력 기능"을 호출하는 데 쓴다.

핵심 주의점
-----------
대상 창이 모달 루프에 들어가면 ``SendMessage`` 는 무한정 블록된다.
그래서 이 모듈은 상태를 읽을 때 ``SendMessageTimeoutW`` 만 쓰고,
새 대화상자를 띄울 수 있는 클릭에는 비동기 ``PostMessage`` 를 쓴다.
"""

import ctypes as C
import ctypes.wintypes as W
import time

u32 = C.WinDLL("user32", use_last_error=True)

ENUMPROC = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)

WM_COMMAND = 0x0111
WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
BM_CLICK = 0x00F5
BM_GETCHECK = 0x00F0
BM_SETCHECK = 0x00F1
SMTO_ABORTIFHUNG = 0x0002

DIALOG_CLASS = "#32770"

u32.SendMessageTimeoutW.argtypes = [
    W.HWND, C.c_uint, W.WPARAM, W.LPARAM, C.c_uint, C.c_uint, C.POINTER(C.c_ulong)
]
u32.SendMessageTimeoutW.restype = W.LPARAM

_keep = []  # 콜백이 가비지 컬렉션되지 않게 붙잡아 둔다


def _cb(fn):
    f = ENUMPROC(fn)
    _keep.append(f)
    return f


def send(hwnd, msg, wparam=0, lparam=0, timeout_ms=3000):
    """블록되지 않는 SendMessage. (성공 여부, 결과) 를 돌려준다."""
    res = C.c_ulong(0)
    ok = u32.SendMessageTimeoutW(
        hwnd, msg, W.WPARAM(wparam), W.LPARAM(lparam),
        SMTO_ABORTIFHUNG, timeout_ms, C.byref(res))
    return bool(ok), res.value


def text(hwnd, timeout_ms=3000):
    ok, n = send(hwnd, WM_GETTEXTLENGTH, 0, 0, timeout_ms)
    if not ok:
        return ""
    buf = C.create_unicode_buffer(n + 2)
    res = C.c_ulong(0)
    u32.SendMessageTimeoutW(hwnd, WM_GETTEXT, W.WPARAM(n + 2),
                            C.cast(buf, C.c_void_p).value,
                            SMTO_ABORTIFHUNG, timeout_ms, C.byref(res))
    return buf.value


def set_text(hwnd, value, timeout_ms=3000):
    buf = C.create_unicode_buffer(value)
    res = C.c_ulong(0)
    u32.SendMessageTimeoutW(hwnd, WM_SETTEXT, W.WPARAM(0),
                            C.cast(buf, C.c_void_p).value,
                            SMTO_ABORTIFHUNG, timeout_ms, C.byref(res))


def window_class(hwnd):
    buf = C.create_unicode_buffer(160)
    u32.GetClassNameW(hwnd, buf, 160)
    return buf.value


def control_id(hwnd):
    return u32.GetDlgCtrlID(hwnd)


def windows_of(pid):
    """해당 프로세스의 최상위 창 목록. 보이지 않는 창도 포함한다."""
    out = []

    def go(hwnd, _):
        owner = W.DWORD()
        u32.GetWindowThreadProcessId(hwnd, C.byref(owner))
        if owner.value == pid:
            out.append(hwnd)
        return True

    u32.EnumWindows(_cb(go), 0)
    return out


def children(hwnd):
    out = []

    def go(child, _):
        out.append(child)
        return True

    u32.EnumChildWindows(hwnd, _cb(go), 0)
    return out


def wait_window(pid, classname=None, title_part=None, timeout=40, exclude=()):
    """조건에 맞는 창을 기다린다. 못 찾으면 None."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        for hwnd in windows_of(pid):
            if hwnd in exclude:
                continue
            if classname and window_class(hwnd) != classname:
                continue
            if title_part and title_part.lower() not in text(hwnd).lower():
                continue
            return hwnd
        time.sleep(0.25)
    return None


def buttons(hwnd):
    """{표시 문자열: 핸들} 형태의 버튼 목록."""
    found = {}
    for child in children(hwnd):
        if window_class(child) == "Button":
            label = text(child)
            if label:
                found[label] = child
    return found


def buttons_by_id(hwnd):
    return {control_id(c): c for c in children(hwnd)
            if window_class(c) == "Button"}


def visible_edits(hwnd):
    return [c for c in children(hwnd)
            if window_class(c) == "Edit" and u32.IsWindowVisible(c)]


def click(hwnd):
    """비동기 클릭. 모달 대화상자를 띄우는 버튼에도 안전하다."""
    u32.PostMessageW(hwnd, BM_CLICK, 0, 0)


def set_check(hwnd, want=True, retries=3):
    """체크박스를 원하는 상태로 만들고 실제 상태를 확인해 돌려준다."""
    for _ in range(retries):
        ok, cur = send(hwnd, BM_GETCHECK)
        if not ok:
            return None
        if bool(cur) == want:
            return True
        click(hwnd)
        time.sleep(0.25)
    ok, cur = send(hwnd, BM_GETCHECK)
    return bool(cur) == want if ok else None


def menu_command(hwnd, command_id):
    """공식 메뉴 항목을 그 명령 ID 로 실행한다."""
    u32.PostMessageW(hwnd, WM_COMMAND, command_id, 0)


def menu_tree(hwnd):
    """창의 메뉴 구조를 읽는다. 어떤 기능이 실제로 있는지 확인하는 용도."""
    out = []
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        return out
    for i in range(u32.GetMenuItemCount(hmenu)):
        buf = C.create_unicode_buffer(160)
        u32.GetMenuStringW(hmenu, i, buf, 160, 0x400)
        entry = {"label": buf.value, "items": []}
        sub = u32.GetSubMenu(hmenu, i)
        if sub:
            for j in range(u32.GetMenuItemCount(sub)):
                buf2 = C.create_unicode_buffer(160)
                u32.GetMenuStringW(sub, j, buf2, 160, 0x400)
                if buf2.value:
                    entry["items"].append(
                        {"label": buf2.value, "command_id": u32.GetMenuItemID(sub, j)})
        out.append(entry)
    return out


def submit_file_dialog(dialog, path, timeout=20):
    """표준 파일 대화상자에 경로를 넣고 확인을 누른다.

    경로가 입력란에 실제로 들어갔는지 확인한 뒤에만 확인을 누른다.
    반환: (성공 여부, 설명)
    """
    deadline = time.time() + timeout
    field = None
    while time.time() < deadline and field is None:
        edits = visible_edits(dialog)
        if edits:
            field = edits[0]
        else:
            time.sleep(0.25)
    if field is None:
        return False, "파일명 입력란을 찾지 못했다"

    set_text(field, path)
    time.sleep(0.4)
    if text(field) != path:
        return False, "입력란에 경로가 들어가지 않았다"

    ok_button = buttons_by_id(dialog).get(1)  # IDOK
    if ok_button is None:
        return False, "확인 버튼을 찾지 못했다"
    click(ok_button)
    return True, "경로 입력 후 확인"


def answer_yes(dialog):
    """예/아니요 확인 대화상자에서 '예'(IDYES=6) 를 누른다."""
    yes = buttons_by_id(dialog).get(6)
    if yes is None:
        return False
    click(yes)
    return True


def kill_quietly(proc):
    try:
        proc.kill()
        proc.wait(timeout=5)
    except Exception:
        pass


BN_CLICKED = 0


def click_dialog_button(dialog, button):
    """대화상자 버튼을 부모에게 WM_COMMAND/BN_CLICKED 를 보내 누른다.

    일부 대화상자는 버튼에 직접 보낸 BM_CLICK 을 처리하지 않는다.
    그런 경우 부모가 받는 알림을 직접 만들어 주어야 한다.
    """
    cid = control_id(button)
    wparam = (BN_CLICKED << 16) | (cid & 0xFFFF)
    u32.PostMessageW(dialog, WM_COMMAND, wparam, button)
