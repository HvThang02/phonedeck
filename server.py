#!/usr/bin/env python3
"""PhoneDeck - biến iPhone thành Stream Deck cho Mac.

Chạy:  python3 server.py
Rồi mở địa chỉ in ra trên iPhone (cùng Wi-Fi), Share -> Add to Home Screen.
Sửa nút trong buttons.json (không cần khởi động lại server).
"""
import json
import os
import secrets
import socket
import subprocess
import shutil
import sys
import threading
import time

import monitor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
BUTTONS_FILE = os.path.join(BASE, "buttons.json")            # mặc định (theo GitHub)
LOCAL_BUTTONS_FILE = os.path.join(BASE, "buttons.local.json")  # bản bạn tự sửa trên iPhone
SETTINGS_FILE = os.path.join(BASE, "settings.json")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/manifest.json": ("manifest.json", "application/manifest+json"),
    "/icon.png": ("icon.png", "image/png"),
}

# ---------------------------------------------------------------- settings

def load_settings():
    s = {}
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            s = json.load(f)
    changed = False
    if not s.get("token"):
        s["token"] = secrets.token_urlsafe(12)
        changed = True
    if not s.get("port"):
        s["port"] = 8765
        changed = True
    if changed:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
    return s


def load_buttons():
    with open(BUTTONS_FILE, encoding="utf-8") as f:
        default = json.load(f)
    if not os.path.exists(LOCAL_BUTTONS_FILE):
        return default
    with open(LOCAL_BUTTONS_FILE, encoding="utf-8") as f:
        cfg = json.load(f)
    merge_new_defaults(cfg, default)
    return cfg


def merge_new_defaults(cfg, default):
    """Nút mặc định mới (có "since" > defaults_rev của bản tự sửa) vẫn hiện
    trong bộ nút đã tự sửa, chèn vào trang cùng tên, sau nút đứng trước nó."""
    rev = cfg.get("defaults_rev", 1)
    have = {b.get("label") for p in cfg["pages"] for b in p.get("buttons", [])}
    for dp in default.get("pages", []):
        prev = None
        for b in dp.get("buttons", []):
            if b.get("since", 1) > rev and b.get("label") in have:
                # nút mặc định đã được nâng cấp: thay bản cũ (bản cũ cũng từ mặc định, có "since")
                for p in cfg["pages"]:
                    for i, x in enumerate(p.get("buttons", [])):
                        if x.get("label") == b.get("label") and "since" in x and x["since"] < b["since"]:
                            p["buttons"][i] = dict(b)
            elif b.get("since", 1) > rev and b.get("label") not in have:
                page = next((p for p in cfg["pages"] if p.get("name") == dp.get("name")), cfg["pages"][0])
                labels = [x.get("label") for x in page["buttons"]]
                i = labels.index(prev) + 1 if prev in labels else len(labels)
                page["buttons"].insert(i, dict(b))
                have.add(b.get("label"))
            prev = b.get("label")


BUTTON_TYPES = {"keys", "app", "url", "phone", "shell", "applescript", "shortcut", "freebuds", "update"}


def save_local_buttons(cfg):
    """Kiểm tra rồi lưu cấu hình tự sửa. Báo ValueError nếu sai."""
    if not isinstance(cfg, dict) or not isinstance(cfg.get("pages"), list) or not cfg["pages"]:
        raise ValueError("Cần ít nhất một trang")
    for p in cfg["pages"]:
        if not isinstance(p, dict) or not str(p.get("name", "")).strip():
            raise ValueError("Trang thiếu tên")
        if not isinstance(p.get("buttons"), list):
            raise ValueError(f"Trang {p.get('name')} thiếu danh sách nút")
        for b in p["buttons"]:
            if not isinstance(b, dict) or b.get("type") not in BUTTON_TYPES:
                raise ValueError(f"Nút {b.get('label', '?')}: loại không hợp lệ")
            if b["type"] == "keys":
                keys_to_applescript(b.get("value", ""))
    with open(BUTTONS_FILE, encoding="utf-8") as f:
        cfg["defaults_rev"] = json.load(f).get("defaults_rev", 1)
    tmp = LOCAL_BUTTONS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, LOCAL_BUTTONS_FILE)


def find_button(button_id):
    """button_id có dạng 'trang-nút', ví dụ '0-3'."""
    try:
        p, b = (int(x) for x in button_id.split("-"))
        page = load_buttons()["pages"][p]
        return page, page["buttons"][b]
    except (ValueError, IndexError, KeyError):
        return None, None


# ---------------------------------------------------------------- actions

KEY_CODES = {
    "space": 49, "return": 36, "enter": 36, "tab": 48, "esc": 53, "escape": 53,
    "delete": 51, "backspace": 51, "fwddelete": 117,
    "left": 123, "right": 124, "down": 125, "up": 126,
    "home": 115, "end": 119, "pageup": 116, "pagedown": 121,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97,
    "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
}
MODIFIERS = {
    "cmd": "command down", "command": "command down",
    "shift": "shift down",
    "opt": "option down", "option": "option down", "alt": "option down",
    "ctrl": "control down", "control": "control down",
}


def keys_to_applescript(combo):
    """'cmd+shift+4' -> AppleScript gửi phím qua System Events."""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    if not parts:
        raise ValueError("Tổ hợp phím rỗng")
    *mods, key = parts
    using = []
    for m in mods:
        if m not in MODIFIERS:
            raise ValueError(f"Phím bổ trợ không hợp lệ: {m}")
        using.append(MODIFIERS[m])
    using_txt = f" using {{{', '.join(using)}}}" if using else ""
    if key in KEY_CODES:
        action = f"key code {KEY_CODES[key]}"
    elif len(key) == 1:
        k = key.replace("\\", "\\\\").replace('"', '\\"')
        action = f'keystroke "{k}"'
    else:
        raise ValueError(f"Phím không hợp lệ: {key}")
    return f'tell application "System Events" to {action}{using_txt}'


HINT_MODS = [("ctrl", "⌃"), ("control", "⌃"), ("opt", "⌥"), ("option", "⌥"),
             ("alt", "⌥"), ("shift", "⇧"), ("cmd", "⌘"), ("command", "⌘")]
HINT_KEYS = {"space": "Space", "return": "↩", "enter": "↩", "tab": "⇥", "esc": "⎋",
             "escape": "⎋", "delete": "⌫", "backspace": "⌫", "fwddelete": "⌦",
             "left": "←", "right": "→", "up": "↑", "down": "↓", "home": "↖",
             "end": "↘", "pageup": "⇞", "pagedown": "⇟"}


def keys_hint(combo):
    """'cmd+shift+4' -> '⇧⌘4' (thứ tự chuẩn của macOS)."""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    if not parts:
        return ""
    *mods, key = parts
    out = ""
    for sym in ["⌃", "⌥", "⇧", "⌘"]:
        if any(dict(HINT_MODS).get(m) == sym for m in mods):
            out += sym
    return out + HINT_KEYS.get(key, key.upper())


def build_command(btn, focus_app=None):
    t = btn.get("type")
    v = btn.get("value", "")
    if t == "app":
        return ["open", "-a", v]
    if t == "url":
        return ["open", v]
    if t == "shell":
        shell = "/bin/zsh" if os.path.exists("/bin/zsh") else "/bin/sh"
        return [shell, "-lc", v]
    if t == "applescript":
        return ["osascript", "-e", v]
    if t == "keys" and os.path.exists(HELPER_SH) and sys.platform == "darwin":
        # Gửi phím qua PhoneDeckHelper.app (có quyền Accessibility riêng)
        keys_to_applescript(v)  # kiểm tra cú pháp
        pre = (f"osascript -e 'tell application \"{focus_app}\" to activate' && sleep 0.15 && "
               if focus_app else "")
        return ["/bin/bash", "-c", pre + f'"{HELPER_SH}" key "$0"', v]
    if t == "keys":
        script = keys_to_applescript(v)
        if focus_app:
            script = (f'tell application "{focus_app}" to activate\n'
                      f"delay 0.15\n{script}")
        return ["osascript", "-e", script]
    if t == "shortcut":
        return ["shortcuts", "run", v]
    raise ValueError(f"Loại nút không hỗ trợ: {t}")


FREEBUDS_APP = os.path.join(BASE, "FreeBudsCtl.app")
HELPER_SH = os.path.join(BASE, "tools", "helper.sh")
_freebuds_lock = threading.Lock()


def _freebuds_src_hash():
    import hashlib
    h = hashlib.sha1()
    for f in ("freebuds/main.swift", "freebuds/build.sh"):
        with open(os.path.join(BASE, f), "rb") as fh:
            h.update(hashlib.sha1(fh.read()).hexdigest().encode() + b"  " +
                     os.path.join(BASE, f).encode() + b"\n")
    return h.hexdigest()


def ensure_freebuds_built():
    """Build FreeBudsCtl.app nếu chưa có hoặc mã nguồn vừa đổi. Trả về lỗi (str) hoặc None."""
    if not os.path.exists(os.path.join(BASE, "freebuds", "main.swift")):
        return "Thiếu freebuds/main.swift"
    stamp = os.path.join(FREEBUDS_APP, ".srchash")
    with _freebuds_lock:
        try:
            if open(stamp).read().strip() == _freebuds_src_hash():
                return None
        except OSError:
            pass
        r = subprocess.run(["/bin/bash", os.path.join(BASE, "freebuds", "build.sh")],
                           capture_output=True, text=True, timeout=300)
        print(r.stdout + r.stderr, flush=True)
        if r.returncode != 0:
            return "Build FreeBudsCtl lỗi: " + (r.stderr or r.stdout).strip()[-300:]
        with open(stamp, "w") as fh:
            fh.write(_freebuds_src_hash())
    return None


_bt_lock = threading.Lock()  # mỗi lúc chỉ một lệnh Bluetooth tới tai nghe


def run_freebuds(mode):
    with _bt_lock:
        return _run_freebuds(mode)


def _run_freebuds(mode):
    err = ensure_freebuds_built()
    if err:
        return False, err
    out = os.path.join(BASE, ".freebuds-battery.out" if mode == "battery" else ".freebuds.out")
    log = os.path.join(BASE, "freebuds.log")
    for f in (out,):
        if os.path.exists(f):
            os.remove(f)
    # Chạy qua "open" để macOS coi FreeBudsCtl là một app riêng (xin quyền Bluetooth)
    try:
        subprocess.run(["open", "-W", "-g", "-n", "-a", FREEBUDS_APP,
                        "--stdout", out, "--stderr", log, "--args", mode],
                       capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return False, "Tai nghe không phản hồi (30s)"
    msg = open(out, encoding="utf-8").read().strip() if os.path.exists(out) else ""
    if not msg:
        return False, "Không có kết quả, xem freebuds.log"
    bad = msg.startswith(("Không", "Đã gửi lệnh nhưng", "Dùng:")) or "chưa kết nối" in msg
    return (not bad), msg


# ---------------------------------------------------------------- núm xoay (dials)

ANC_STEPS = ["off", "aware", "anc"]  # nấc 0, 1, 2
ANC_LABELS = ["Tắt", "Xuyên âm", "Chống ồn"]
_dial_state = {"anc": None, "mic_last": 75}


def osa(*lines):
    args = ["osascript"]
    for l in lines:
        args += ["-e", l]
    r = subprocess.run(args, capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "osascript lỗi")
    return r.stdout.strip()


def volume_settings():
    out = osa("set s to get volume settings",
              'return (output volume of s as text) & "," & (input volume of s as text) & "," & (output muted of s as text)')
    o, i, m = out.split(",")
    return int(float(o)) if o != "missing value" else 0, int(float(i)) if i != "missing value" else 0, m == "true"


def dial_values(cfg_dials):
    vals = []
    try:
        out_v, in_v, muted = volume_settings()
    except Exception:  # noqa: BLE001 - không phải macOS
        out_v, in_v, muted = 0, 0, False
    for d in cfg_dials:
        t = d.get("type")
        if t == "volume":
            vals.append({"value": out_v, "text": "Tắt tiếng" if muted else f"{out_v}%", "dim": muted})
        elif t == "mic":
            vals.append({"value": in_v, "text": "Tắt mic" if in_v == 0 else f"{in_v}%", "dim": in_v == 0})
        elif t == "anc":
            a = _dial_state["anc"]
            vals.append({"value": a if a is not None else 0,
                         "text": ANC_LABELS[a] if a is not None else "—", "dim": a is None})
        else:
            vals.append({"value": 0, "text": "?"})
    return vals


def dial_set(d, value=None, press=False):
    """Đổi giá trị một núm. Trả về thông báo."""
    t = d.get("type")
    if t == "volume":
        if press:
            osa("set volume output muted (not (output muted of (get volume settings)))")
            return "Đã đổi tắt/bật tiếng"
        v = max(0, min(100, int(value)))
        osa(f"set volume output volume {v}", "set volume output muted false")
        return f"Âm lượng {v}%"
    if t == "mic":
        _, cur, _ = volume_settings()
        if press:
            if cur > 0:
                _dial_state["mic_last"] = cur
                v = 0
            else:
                v = _dial_state["mic_last"] or 75
        else:
            v = max(0, min(100, int(value)))
        osa(f"set volume input volume {v}")
        return "Tắt mic" if v == 0 else f"Mic {v}%"
    if t == "anc":
        cur = _dial_state["anc"] if _dial_state["anc"] is not None else 0
        step = (cur + 1) % 3 if press else max(0, min(2, int(value)))
        ok, msg = run_freebuds(ANC_STEPS[step])
        if ok:
            _dial_state["anc"] = step
            return msg
        raise RuntimeError(msg)
    raise RuntimeError(f"Loại núm không hỗ trợ: {t}")


def refresh_anc_state():
    """Đọc chế độ chống ồn hiện tại của tai nghe (chạy nền, vì mất 1-2 giây)."""
    try:
        ok, msg = run_freebuds("status")
        for i, name in enumerate(["Tắt chống ồn", "Xuyên âm", "Chống ồn"]):
            if ok and msg.endswith(name):
                _dial_state["anc"] = i
    except Exception:  # noqa: BLE001
        pass


def run_button(btn, focus_app=None):
    if btn.get("type") == "freebuds":
        ok, msg = run_freebuds(btn.get("value", "status"))
        if ok and btn.get("value") in ANC_STEPS:
            _dial_state["anc"] = ANC_STEPS.index(btn.get("value"))
        return ok, msg
    if btn.get("type") == "update":
        try:
            return True, check_update()[1]
        except Exception as e:  # noqa: BLE001
            return False, f"Lỗi cập nhật: {e}"
    cmd = build_command(btn, btn.get("app", focus_app))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except FileNotFoundError as e:
        return False, f"Không tìm thấy lệnh: {e.filename}"
    except subprocess.TimeoutExpired:
        return False, "Quá thời gian (20s)"
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    if r.returncode != 0:
        return False, err or out or f"Mã lỗi {r.returncode}"
    return True, out


# ---------------------------------------------------------------- auto update

UPDATE_INTERVAL = 300  # giây: kiểm tra bản mới trên GitHub mỗi 5 phút
WATCHED = ["server.py"]  # đổi file này thì tự khởi động lại
_update_lock = threading.Lock()


def git(*args):
    r = subprocess.run(["git", "-C", BASE, *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or f"git {args[0]} lỗi")
    return r.stdout.strip()


def current_version():
    try:
        return git("rev-parse", "--short", "HEAD")
    except Exception:  # noqa: BLE001
        return "local"


def restart():
    print("Khởi động lại PhoneDeck…", flush=True)
    os.execv(sys.executable, [sys.executable, os.path.join(BASE, "server.py")])


def check_update():
    """Trả về (đã_cập_nhật, thông_báo). Tự khởi động lại nếu có bản mới."""
    if not os.path.isdir(os.path.join(BASE, ".git")):
        return False, "Thư mục chưa kết nối GitHub (chạy setup.sh)"
    with _update_lock:
        git("fetch", "-q", "origin", "main")
        local, remote = git("rev-parse", "HEAD"), git("rev-parse", "origin/main")
        if local == remote:
            return False, f"Đang là bản mới nhất ({local[:7]})"
        # Giữ lại buttons.json nếu bạn đã tự sửa trên Mac
        if git("status", "--porcelain", "buttons.json"):
            stamp = time.strftime("%Y%m%d-%H%M%S")
            shutil.copy(BUTTONS_FILE, os.path.join(BASE, f"buttons.backup-{stamp}.json"))
        git("reset", "-q", "--hard", "origin/main")
        print(f"Đã cập nhật {local[:7]} -> {remote[:7]}", flush=True)
    threading.Timer(1.0, restart).start()  # trả lời iPhone xong rồi mới restart
    return True, f"Đã cập nhật lên {remote[:7]}, đang khởi động lại…"


def _mtimes():
    return {f: os.path.getmtime(os.path.join(BASE, f)) for f in WATCHED}


def updater_loop():
    start = _mtimes()
    last_check = 0.0
    while True:
        time.sleep(3)
        if _mtimes() != start:  # file bị chép đè bằng tay
            restart()
        if time.time() - last_check >= UPDATE_INTERVAL:
            last_check = time.time()
            try:
                check_update()
            except Exception as e:  # noqa: BLE001 - mất mạng, chưa có git…
                print(f"Kiểm tra cập nhật lỗi: {e}", flush=True)


# ---------------------------------------------------------------- http

# ---------------------------------------------------------------- cài pin iPhone (Phím tắt iOS)
sys.path.insert(0, os.path.join(BASE, "tools"))
LOCAL_HOST = ""
SHORTCUTS = {  # tên file -> (tên phím tắt, trạng thái sạc gửi lên)
    "sac": ("PhoneDeck Cắm sạc", True),
    "rut": ("PhoneDeck Rút sạc", False),
    "pin": ("PhoneDeck Pin", None),
}


def phone_setup_page(token):
    def btn(kind, label):
        return (f"<a class=b href='/shortcut/{kind}.shortcut?t={token}'>{label}</a>")
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Cài pin iPhone</title><style>"
            "body{background:#000;color:#e5e5ea;font:15px -apple-system,system-ui;margin:0;padding:18px 18px 40px;max-width:640px}"
            "h1{font-size:22px;margin:4px 0 14px}h2{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#8e8e93;margin:26px 0 10px}"
            ".b{display:block;background:#1c1c1e;border:1px solid #2c2c2e;color:#fff;text-decoration:none;border-radius:14px;"
            "padding:14px 16px;margin:8px 0;font-weight:600}.b small{display:block;color:#8e8e93;font-weight:400;margin-top:2px}"
            "ol{padding-left:20px;line-height:1.6}li{margin:6px 0}b{color:#fff}.n{color:#8e8e93;font-size:13px}a.k{color:#0a84ff}</style>"
            "<a class=k href='javascript:history.back()'>← Quay lại</a><h1>Cài pin iPhone</h1>"
            "<div class=n>Cần app <b>Phím tắt</b> (tải miễn phí trên App Store nếu đã xoá). Mỗi nút bên dưới thêm 1 phím tắt — "
            "bấm nút → <b>Tải về</b> → mở file → <b>Thêm phím tắt</b>.</div>"
            "<h2>1 · Thêm 3 phím tắt</h2>"
            + btn("sac", "PhoneDeck Cắm sạc<small>Gửi pin + đang sạc</small>")
            + btn("rut", "PhoneDeck Rút sạc<small>Gửi pin + không sạc</small>")
            + btn("pin", "PhoneDeck Pin<small>Chỉ gửi % pin (dùng cho mốc pin / giờ trong ngày)</small>")
            + "<h2>2 · Tạo tự động hoá</h2><ol>"
            "<li>Phím tắt → tab <b>Tự động hoá</b> → <b>+</b> → <b>Bộ sạc</b> → chỉ chọn <b>Được kết nối</b> → "
            "<b>Chạy ngay lập tức</b> → Tiếp → chọn <b>PhoneDeck Cắm sạc</b>.</li>"
            "<li>Làm lại như trên, chọn <b>Bị ngắt kết nối</b> → <b>PhoneDeck Rút sạc</b>.</li>"
            "<li>(Tuỳ chọn) <b>+</b> → <b>Mức pin</b> → Giảm xuống dưới 50% → <b>PhoneDeck Pin</b>. Lặp lại với 20%.</li>"
            "<li>(Tuỳ chọn) <b>+</b> → <b>Thời gian trong ngày</b> (vd 9:00, 13:00, 18:00) → <b>PhoneDeck Pin</b>.</li></ol>"
            "<div class=n>Tắt “Thông báo khi chạy” để không bị hiện thông báo. Lần đầu chạy, iPhone có thể hỏi cho phép kết nối "
            "tới máy Mac — chọn <b>Cho phép</b>.</div>")


class Handler(BaseHTTPRequestHandler):
    server_version = "PhoneDeck/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        token = self.headers.get("X-Token", "") or parse_qs(urlparse(self.path).query).get("t", [""])[0]
        return secrets.compare_digest(token, SETTINGS["token"])

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/log":
            # Trang xem log trên iPhone: /log?t=MÃ
            q = parse_qs(urlparse(self.path).query)
            if not secrets.compare_digest(q.get("t", [""])[0], SETTINGS["token"]):
                return self._send(401, "Sai mã truy cập", "text/plain; charset=utf-8")
            parts = []
            for name, n in (("jarvis-shutdown.log", 30), ("zalo-call.log", 80), ("freebuds.log", 60), ("phonedeck.log", 40)):
                fp = os.path.join(BASE, name)
                if os.path.exists(fp):
                    with open(fp, encoding="utf-8", errors="replace") as fh:
                        lines = [l for l in fh.readlines() if '"GET /' not in l]
                    parts.append(f"######## {name} (cuối {n} dòng)\n" + "".join(lines[-n:]))
            parts.append(f"######## bản {VERSION}")
            import html as _html
            body = ("<!doctype html><meta name=viewport content='width=device-width'>"
                    "<body style='background:#000;color:#ddd;font:12px ui-monospace,monospace;margin:0'>"
                    "<div style='position:sticky;top:0;background:#111;padding:10px'>"
                    "<a href='javascript:history.back()' style='color:#fff'>← Quay lại</a> &nbsp; "
                    "<button onclick=\"var r=document.createRange();r.selectNodeContents(document.getElementById('l'));"
                    "var s=getSelection();s.removeAllRanges();s.addRange(r);"
                    "this.textContent=document.execCommand('copy')?'Đã copy':'Đã chọn, bấm Copy'\">Copy tất cả</button></div>"
                    "<pre id=l style='white-space:pre-wrap;padding:10px'>"
                    + _html.escape("\n".join(parts)) + "</pre>")
            return self._send(200, body, "text/html; charset=utf-8")
        if path in STATIC:
            name, ctype = STATIC[path]
            fp = os.path.join(BASE, name)
            if not os.path.exists(fp):
                return self._send(404, {"error": "not found"})
            with open(fp, "rb") as f:
                return self._send(200, f.read(), ctype)
        if path == "/api/config":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            return self._send(200, {"config": load_buttons(),
                                    "custom": os.path.exists(LOCAL_BUTTONS_FILE)})
        if path == "/phone-setup":
            if not self._authorized():
                return self._send(401, "Sai mã truy cập", "text/plain; charset=utf-8")
            return self._send(200, phone_setup_page(SETTINGS["token"]), "text/html; charset=utf-8")
        if path.startswith("/shortcut/") and path.endswith(".shortcut"):
            if not self._authorized():
                return self._send(401, "Sai mã truy cập", "text/plain; charset=utf-8")
            kind = path[len("/shortcut/"):-len(".shortcut")]
            spec = SHORTCUTS.get(kind)
            if not spec:
                return self._send(404, "Không có", "text/plain; charset=utf-8")
            import ios_shortcut
            host = f"{LOCAL_HOST}.local:{SETTINGS.get('port', 8765)}" if LOCAL_HOST else self.headers.get("Host", "")
            try:
                data = ios_shortcut.signed("http://" + host, SETTINGS["token"], spec[1],
                                           os.path.join(BASE, ".shortcuts"), title=spec[0])
            except RuntimeError as e:
                return self._send(500, str(e), "text/plain; charset=utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{kind}.shortcut"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/phone":  # Phím tắt iOS: /api/phone?t=TOKEN&b=85&c=1
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            q = parse_qs(urlparse(self.path).query)
            try:
                d = monitor.set_phone(q["b"][0], q.get("c", [None])[0], q.get("n", [None])[0])
            except (KeyError, ValueError):
                return self._send(400, {"error": "Cần b=phần trăm pin"})
            return self._send(200, {"ok": True, "phone": d})
        if path == "/api/monitor":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            return self._send(200, monitor.snapshot())
        if path == "/api/dials":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            dials = load_buttons().get("dials", [])
            return self._send(200, {"values": dial_values(dials)})
        if path == "/api/buttons":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            try:
                cfg = load_buttons()
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"error": f"Lỗi đọc buttons.json: {e}"})
            pages = []
            for pi, page in enumerate(cfg.get("pages", [])):
                pages.append({
                    "name": page.get("name", f"Trang {pi + 1}"),
                    "buttons": [
                        {
                            "id": f"{pi}-{bi}",
                            "label": b.get("label", ""),
                            "icon": b.get("icon", ""),
                            "hint": b.get("hint") or (keys_hint(b.get("value", ""))
                                                      if b.get("type") == "keys" else ""),
                            # Nút "phone": mở link ngay trên iPhone, không chạy gì trên Mac
                            **({"phone_url": b.get("value", "")} if b.get("type") == "phone" else {}),
                            **({"confirm": b["confirm"]} if b.get("confirm") else {}),
                        }
                        for bi, b in enumerate(page.get("buttons", []))
                    ],
                })
            dials = [{"label": d.get("label", ""), "icon": d.get("icon", ""),
                      "type": d.get("type", ""), "steps": ANC_LABELS if d.get("type") == "anc" else None}
                     for d in cfg.get("dials", [])]
            return self._send(200, {"version": VERSION, "columns": cfg.get("columns", 3),
                                    "pages": pages, "dials": dials})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/phone":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
                j = json.loads(self.rfile.read(length) or b"{}")
                d = monitor.set_phone(j.get("battery", j.get("b")), j.get("charging", j.get("c")), j.get("name"))
            except (TypeError, ValueError):
                return self._send(400, {"error": "Cần battery"})
            return self._send(200, {"ok": True, "phone": d})
        if path in ("/api/config", "/api/config/reset"):
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            try:
                if path.endswith("reset"):
                    if os.path.exists(LOCAL_BUTTONS_FILE):
                        os.replace(LOCAL_BUTTONS_FILE, LOCAL_BUTTONS_FILE + ".bak")
                    return self._send(200, {"ok": True, "message": "Đã khôi phục mặc định"})
                length = int(self.headers.get("Content-Length", "0") or 0)
                save_local_buttons(json.loads(self.rfile.read(length) or b"{}"))
                return self._send(200, {"ok": True, "message": "Đã lưu"})
            except (ValueError, json.JSONDecodeError) as e:
                return self._send(400, {"ok": False, "error": str(e)})
        if path == "/api/dial":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            length = int(self.headers.get("Content-Length", "0") or 0)
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                dials = load_buttons().get("dials", [])
                d = dials[int(data["index"])]
                msg = dial_set(d, data.get("value"), bool(data.get("press")))
                return self._send(200, {"ok": True, "message": msg, "values": dial_values(dials)})
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"ok": False, "message": str(e)})
        if path == "/api/update":
            if not self._authorized():
                return self._send(401, {"error": "Sai mã truy cập"})
            try:
                ok, msg = check_update()
                return self._send(200, {"ok": True, "updated": ok, "message": msg})
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"ok": False, "message": f"Lỗi cập nhật: {e}"})
        if path != "/api/run":
            return self._send(404, {"error": "not found"})
        if not self._authorized():
            return self._send(401, {"error": "Sai mã truy cập"})
        length = int(self.headers.get("Content-Length", "0") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "JSON không hợp lệ"})
        page, btn = find_button(str(data.get("id", "")))
        if not btn:
            return self._send(404, {"error": "Không có nút này"})
        try:
            ok, msg = run_button(btn, page.get("app"))
        except ValueError as e:
            ok, msg = False, str(e)
        self.log_message("RUN %s -> %s", btn.get("label"), "ok" if ok else msg)
        return self._send(200 if ok else 500, {"ok": ok, "message": msg})


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # không gửi gói tin nào
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


SETTINGS = load_settings()
VERSION = current_version()

if __name__ == "__main__":
    port = int(SETTINGS["port"])
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=updater_loop, daemon=True).start()
    monitor.start(lambda: SETTINGS, run_freebuds if sys.platform == "darwin" else None)
    if sys.platform == "darwin":  # build sẵn FreeBudsCtl để lần bấm đầu không phải chờ
        threading.Thread(target=ensure_freebuds_built, daemon=True).start()
        threading.Thread(target=refresh_anc_state, daemon=True).start()
        if os.path.exists(os.path.join(BASE, ".jarvis-resume")):
            # vừa khởi động lại bằng nút: nhắn Jarvis làm tiếp task (chạy riêng, không chặn server)
            with open(os.path.join(BASE, "jarvis-shutdown.log"), "a") as lf:
                subprocess.Popen(["/usr/bin/python3", os.path.join(BASE, "tools", "jarvis_shutdown.py"), "--resume"],
                                 stdout=lf, stderr=lf, start_new_session=True)
        # build sẵn PhoneDeckHelper (gửi phím + click)
        threading.Thread(target=lambda: subprocess.run(
            ["/bin/bash", HELPER_SH, "--build"],
            capture_output=True), daemon=True).start()
    url = f"http://{local_ip()}:{port}/?t={SETTINGS['token']}"
    # Tên Bonjour (.local) không đổi khi router cấp IP mới -> nên dùng link này
    try:
        host = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True,
                              text=True, timeout=5).stdout.strip()
        LOCAL_HOST = host
    except Exception:  # noqa: BLE001
        host = ""
    stable = f"http://{host}.local:{port}/?t={SETTINGS['token']}" if host else ""
    print("=" * 60)
    print(f" PhoneDeck đang chạy (bản {VERSION})")
    if stable:
        print(f" Mở trên iPhone (nên dùng, không đổi khi đổi IP):  {stable}")
    print(f" Hoặc theo IP hiện tại:  {url}")
    print(" (Safari -> nút Chia sẻ -> Thêm vào MH chính)")
    print("=" * 60, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
