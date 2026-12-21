"""Small Windows adapter. Never execute strings supplied by a user, webpage or LLM."""

import base64
import ctypes
import io
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

from .commands import APPS, normalize

WINDOWS = sys.platform == "win32"
MEDIA = {"up": 0xAF, "down": 0xAE, "mute": 0xAD, "play": 0xB3, "next": 0xB0, "previous": 0xB1}
TITLE = "Sense · Local"


def execute(kind, arg):
    if not WINDOWS:
        raise OSError("Windows only")
    if kind == "open" and arg in APPS.values():
        root = Path(os.environ["SystemRoot"])
        exe = (root if arg == "explorer" else root / "System32") / (arg + ".exe")
        subprocess.Popen([str(exe)], cwd=root)
    elif kind in MEDIA:
        key = MEDIA[kind]
        user32 = ctypes.windll.user32
        user32.keybd_event(key, 0, 0, 0)
        user32.keybd_event(key, 0, 2, 0)
    else:
        raise ValueError("Invalid action")


def hotkey(callback, report):
    """Call from a daemon thread. No keyboard hooks, just Ctrl+Alt+Space."""
    user = ctypes.windll.user32
    if not user.RegisterHotKey(None, 1, 0x4003, 0x20):
        report(False)
        return
    report(True)
    msg = wintypes.MSG()
    try:
        while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x312:
                callback()
    finally:
        user.UnregisterHotKey(None, 1)


def windows():
    """Visible, non-minimized windows, front to back. Only called for user requests."""
    user = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        hwnd = wintypes.HWND(handle)
        if not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):
            return True
        title = ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(hwnd, title, len(title))
        if not title.value or TITLE in title.value or title.value == "Program Manager":
            return True
        cloaked = wintypes.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found.append({"handle": handle, "pid": pid.value, "title": title.value})
        return len(found) < 60

    user.EnumWindows(visit, 0)
    return found


def find_window(chosen, available):
    if not available or (chosen and chosen not in available):
        raise ValueError("Window changed")
    return chosen or available[0]


def capture(window, rect=None):
    from PIL import ImageDraw, ImageGrab

    hwnd = wintypes.HWND(window["handle"])
    bounds = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(bounds)):
        raise ValueError("No window")
    image = ImageGrab.grab(window=window["handle"])
    if rect:
        box = [v - (bounds.left if i % 2 == 0 else bounds.top) for i, v in enumerate(rect)]
        ImageDraw.Draw(image).rounded_rectangle(box, radius=6, outline="#175aff", width=4)
    image.thumbnail((1440, 1080))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=86)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def nodes(window):
    import uiautomation as auto

    root = auto.ControlFromHandle(window["handle"])
    if not root or root.ProcessId != window["pid"]:
        raise ValueError("Window changed")
    for i, (control, _) in enumerate(auto.WalkControl(root, maxDepth=14)):
        if i >= 900:
            break
        if control.ControlTypeName not in (
            "ButtonControl",
            "MenuItemControl",
            "HyperlinkControl",
            "TabItemControl",
            "CheckBoxControl",
        ):
            continue
        if control.IsOffscreen or not control.IsEnabled or control.IsPassword:
            continue
        label = control.Name
        if not label or len(label) > 120:
            continue
        r = control.BoundingRectangle
        if r.right <= r.left or r.bottom <= r.top:
            continue
        yield (
            {
                "label": label,
                "rect": [r.left, r.top, r.right, r.bottom],
                "rid": list(control.GetRuntimeId()),
                "aid": control.AutomationId,
                "kind": control.ControlTypeName,
            },
            control,
        )


def resolve(items, target):
    matches = [
        (meta, control)
        for meta, control in items
        if normalize(meta["label"].replace("&", "")) == target
    ]
    if len(matches) != 1:
        return None, None
    return matches[0]


def worker(request):
    import uiautomation as auto

    ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    choices = windows()
    if request["kind"] == "windows":
        return {"windows": choices}
    w = find_window(request.get("window"), choices)
    kind = request["kind"]
    if kind == "capture":
        return {"image": capture(w), "title": w["title"]}
    items = list(nodes(w))
    if kind == "candidates":
        # Ambiguous labels are excluded even when the controls have different positions.
        labels = [normalize(m["label"].replace("&", "")) for m, _ in items]
        unique = [m for (m, _), label in zip(items, labels) if label and labels.count(label) == 1]
        return {"items": unique[:60]}
    if kind == "controls":
        return {"labels": [m["label"] for m, _ in items][:50], "title": w["title"]}
    meta, control = resolve(items, request["target"])
    if not meta:
        return {
            "unresolved": True,
            "labels": [m["label"] for m, _ in items][:30],
            "title": w["title"],
        }
    pattern = control.GetPattern(auto.PatternId.InvokePattern)
    if kind == "invoke":
        if (
            meta != request["expected"]
            or not pattern
            or w not in windows()
            or time.monotonic() > request["expires"]
        ):
            raise ValueError("Stale target")
        if not pattern.Invoke(waitTime=0):
            raise ValueError("UIA rejected invoke")
        return {"ok": True}
    return {
        "image": capture(w, meta["rect"]),
        "window": w,
        "meta": meta,
        "canInvoke": bool(pattern),
    }


def inspect_window(kind, **kwargs):
    """Isolate slow or hung COM providers, including native capture, from the chat loop."""
    if not WINDOWS:
        raise OSError("Windows only")
    result = subprocess.run(
        [sys.executable, "-m", "sense.desktop"],
        input=json.dumps(dict(kind=kind, **kwargs)).encode(),
        capture_output=True,
        timeout=8,
        creationflags=subprocess.CREATE_NO_WINDOW,
        cwd=Path(__file__).resolve().parents[1],
        check=True,
    )
    return json.loads(result.stdout.splitlines()[-1])


if __name__ == "__main__":
    print(json.dumps(worker(json.load(sys.stdin))))


def resize_app(pid, restore=None):
    """Pin only our app window. Do not touch the user's regular browser windows."""
    user = ctypes.windll.user32
    handles = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        hwnd = wintypes.HWND(handle)
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(512)
            user.GetWindowTextW(hwnd, title, len(title))
            if TITLE in title.value:
                handles.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    if len(handles) != 1:
        raise OSError("Sense app window unavailable")
    hwnd = handles[0]
    if restore:
        if not user.SetWindowPos(hwnd, -2, *restore[:4], 0x40):
            raise OSError("Window restore failed")
        if restore[4]:
            user.ShowWindow(hwnd, 3)
        return None
    zoomed = user.IsZoomed(hwnd)
    if zoomed:
        user.ShowWindow(hwnd, 9)
    bounds = wintypes.RECT()
    if not user.GetWindowRect(hwnd, ctypes.byref(bounds)):
        raise OSError("Unable to find window position")
    w, h = bounds.right - bounds.left, bounds.bottom - bounds.top
    if not user.SetWindowPos(hwnd, -1, bounds.right - min(w, 440), bounds.top, 440, 440, 0x40):
        raise OSError("Pin failed")
    return (bounds.left, bounds.top, w, h, zoomed)
