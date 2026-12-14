#!/usr/bin/env python3
"""Tắt máy an toàn: nhắn Jarvis (Jarvis Studio) dừng hết task, chờ Jarvis báo xong rồi mới tắt máy.

Gửi tin qua POST /notify/v1 của Jarvis Studio (cổng "Nhắn Bot từ script", token ở
~/.config/claude-bot/notify-token), rồi đọc transcript của các Bot để chờ câu trả lời có MARKER.

  python3 jarvis_shutdown.py            # nhắn, chờ, rồi tắt máy
  python3 jarvis_shutdown.py --dry-run  # như trên nhưng KHÔNG tắt máy (để thử)
  python3 jarvis_shutdown.py --restart  # khởi động lại thay vì tắt máy

Cấu hình thêm trong ~/phonedeck/settings.json (không bắt buộc):
  "jarvis_name": "Jarvis"      tên Bot trong Jarvis Studio
  "jarvis_timeout_min": 10     chờ tối đa bao nhiêu phút
  "jarvis_timeout_action": "cancel"  hết giờ thì "cancel" (không tắt) hoặc "shutdown"
"""
import glob
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HOME = os.path.expanduser("~")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(BASE, "jarvis-shutdown.log")
LOCK = os.path.join(BASE, ".jarvis-shutdown.lock")
DATA = os.path.join(HOME, "Library", "Application Support", "Claude Bot")
TOKEN_FILE = os.path.join(HOME, ".config", "claude-bot", "notify-token")
MARKER = "JARVIS_OK_TAT_MAY"
DRY = "--dry-run" in sys.argv
RESTART = "--restart" in sys.argv          # khởi động lại thay vì tắt máy
ACT = "khởi động lại máy" if RESTART else "tắt máy"
ACT_UP = "KHỞI ĐỘNG LẠI MÁY" if RESTART else "TẮT MÁY"


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def notify_mac(text):
    try:
        subprocess.run(["osascript", "-e", f'display notification {json.dumps(text)} with title "PhoneDeck"'],
                       capture_output=True, timeout=10)
    except Exception:  # noqa: BLE001
        pass


def settings():
    try:
        with open(os.path.join(BASE, "settings.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def coordinator_port():
    out = subprocess.run(["ps", "ax", "-o", "command="], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "coordinator/dist/main.js" in line:
            m = re.search(r"--port[ =](\d+)", line)
            if m:
                return int(m.group(1))
    return 47321


def transcripts():
    return glob.glob(os.path.join(DATA, "agents", "*", "transcript.jsonl"))


def is_reply(line):
    """Dòng transcript có MARKER và không phải chính tin mình gửi đi."""
    if MARKER not in line:
        return False
    # tin mình gửi được lưu dạng <system_note kind="notify"> -> bỏ qua
    if "system_note" in line or '"notify"' in line or "kind=\\\"notify" in line:
        return False
    return True


def main():
    cfg = settings()
    name = cfg.get("jarvis_name", "Jarvis")
    timeout = float(cfg.get("jarvis_timeout_min", 10)) * 60
    on_timeout = cfg.get("jarvis_timeout_action", "cancel")

    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < timeout + 60:
        log("Đang chờ Jarvis từ lần bấm trước rồi, bỏ qua.")
        return 0
    open(LOCK, "w").close()
    try:
        return run(name, timeout, on_timeout)
    finally:
        try:
            os.remove(LOCK)
        except OSError:
            pass


def run(name, timeout, on_timeout):
    log(f"=== Bắt đầu{f' (THỬ, không {ACT})' if DRY else ''}: nhắn {name}")
    try:
        token = open(TOKEN_FILE, encoding="utf-8").read().strip()
    except OSError:
        log(f"LỖI: không đọc được {TOKEN_FILE}. Jarvis Studio có đang chạy không?")
        notify_mac(f"Không nhắn được Jarvis — chưa {ACT}")
        return 1

    # Ghi nhớ vị trí cuối của mọi transcript, chỉ đọc phần mới sau khi gửi
    offsets = {p: os.path.getsize(p) for p in transcripts()}

    text = (f"[PhoneDeck] Mình vừa bấm nút {ACT_UP} trên điện thoại. "
            f"Jarvis hãy dừng hết mọi task và agent đang chạy (lưu lại tiến độ cần thiết để lần sau làm tiếp). "
            f"Khi đã dừng hết và có thể {ACT} an toàn, hãy trả lời một dòng có đúng mã: "
            f"{MARKER} . Nếu có việc không thể dừng, hãy nói rõ và KHÔNG gửi mã đó.")
    port = coordinator_port()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/notify/v1",
        data=json.dumps({"to": name, "text": text, "from": "PhoneDeck"}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            log(f"Đã gửi (HTTP {r.status}): {r.read().decode('utf-8', 'replace')[:300]}")
    except urllib.error.HTTPError as e:
        log(f"LỖI gửi tin: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
        notify_mac(f"Jarvis không nhận tin — chưa {ACT}")
        return 1
    except Exception as e:  # noqa: BLE001
        log(f"LỖI gửi tin tới cổng {port}: {e}")
        notify_mac(f"Không kết nối được Jarvis Studio — chưa {ACT}")
        return 1

    notify_mac(f"Đã nhắn Jarvis dừng task, chờ Jarvis báo xong sẽ {ACT}")
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(3)
        for p in transcripts():
            start = offsets.get(p, 0)
            size = os.path.getsize(p)
            if size <= start:
                continue
            with open(p, "rb") as f:
                f.seek(start)
                chunk = f.read(size - start)
            # chỉ xử lý các dòng đã ghi xong
            end = chunk.rfind(b"\n") + 1
            offsets[p] = start + end
            for raw in chunk[:end].splitlines():
                line = raw.decode("utf-8", "replace")
                if is_reply(line):
                    log(f"Jarvis đã báo xong ({os.path.basename(os.path.dirname(p))}).")
                    return shutdown()
    log(f"Hết {int(timeout / 60)} phút mà Jarvis chưa báo xong.")
    if on_timeout == "shutdown":
        return shutdown()
    notify_mac(f"Jarvis chưa báo dừng xong — KHÔNG {ACT}")
    return 2


def shutdown():
    if DRY:
        log(f"THỬ: tới đây sẽ {ACT} (không làm vì --dry-run).")
        notify_mac(f"Thử xong: Jarvis đã báo, lẽ ra sẽ {ACT}")
        return 0
    log(ACT.capitalize() + ".")
    cmd = "restart" if RESTART else "shut down"
    subprocess.run(["osascript", "-e", f'tell application "System Events" to {cmd}'], timeout=30)
    return 0


if __name__ == "__main__":
    sys.exit(main())
