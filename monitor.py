"""Trang Theo dõi: web còn sống không, lượt truy cập, usage các tài khoản AI, pin thiết bị.

Chạy nền trong server.py, gom dữ liệu vào STATE; iPhone đọc qua GET /api/monitor.
"""
import json
import os
import re
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request

HOME = os.path.expanduser("~")
JARVIS_DATA = os.path.join(HOME, "Library", "Application Support", "Claude Bot")

STATE = {"sites": [], "traffic": None, "usage": [], "providers": [], "battery": [], "phone": None, "updated": 0}
PHONE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".phone-battery.json")
_lock = threading.Lock()
_traffic_prev = None  # (thời điểm, tổng request) để tính request/phút


def _set(key, value):
    with _lock:
        STATE[key] = value
        STATE["updated"] = time.time()


def snapshot():
    with _lock:
        return json.loads(json.dumps(STATE))


# ---------------------------------------------------------------- pin điện thoại
# Safari trên iPhone không cho web đọc pin, nên iPhone tự gửi lên (Phím tắt iOS, hoặc trình duyệt có getBattery).

def set_phone(pct, charging=None, name=None):
    raw = str(pct).replace("%", "").replace(",", ".").strip()
    v = float(raw)
    if v <= 1 and "." in raw:  # một số máy trả 0.85 thay vì 85
        v *= 100
    pct = max(0, min(100, int(round(v))))
    if charging is None:  # không gửi -> giữ trạng thái sạc lần trước
        ch = (STATE.get("phone") or {}).get("charging")
    else:
        import unicodedata
        c = "".join(x for x in unicodedata.normalize("NFD", str(charging).strip().lower()) if not unicodedata.combining(x))
        ch = c in ("1", "true", "yes", "co", "charging", "dang sac", "connected", "charged", "full")
    data = {"pct": pct, "charging": ch, "name": (name or "iPhone")[:40], "t": time.time()}
    _set("phone", data)
    try:
        with open(PHONE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass
    return data


def _load_phone():
    try:
        with open(PHONE_FILE, encoding="utf-8") as f:
            STATE["phone"] = json.load(f)
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------- web

def check_site(url, history):
    t0 = time.time()
    status, err = None, ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PhoneDeck-monitor/1.0"})
        with urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context()) as r:
            status = r.status
    except urllib.error.HTTPError as e:
        status = e.code
    except Exception as e:  # noqa: BLE001
        err = str(getattr(e, "reason", e))[:80]
    ms = int((time.time() - t0) * 1000)
    ok = status is not None and 200 <= status < 400
    history = (history + [1 if ok else 0])[-30:]
    return {"url": url, "name": re.sub(r"^https?://(www\.)?", "", url).rstrip("/"),
            "ok": ok, "status": status, "ms": ms, "error": err, "checked": time.time(),
            "history": history}


def traffic(settings):
    """Số người đang xem nếu web có endpoint đếm (visitors_url), không thì request/phút từ cloudflared."""
    global _traffic_prev
    url = settings.get("visitors_url")
    if url:
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                j = json.loads(r.read())
            n = j.get("count", j.get("visitors", j.get("online")))
            if n is not None:
                return {"kind": "visitors", "value": int(n)}
        except Exception:  # noqa: BLE001
            pass
    port = settings.get("cloudflared_metrics_port", 20241)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5) as r:
            text = r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None
    total = 0.0
    for m in re.finditer(r"^cloudflared_tunnel_total_requests(?:\{[^}]*\})?\s+([0-9.eE+]+)", text, re.M):
        total += float(m.group(1))
    conc = 0.0
    for m in re.finditer(r"^cloudflared_tunnel_concurrent_requests_per_tunnel(?:\{[^}]*\})?\s+([0-9.eE+]+)", text, re.M):
        conc += float(m.group(1))
    now = time.time()
    rate = None
    if _traffic_prev and now > _traffic_prev[0] and total >= _traffic_prev[1]:
        rate = (total - _traffic_prev[1]) / (now - _traffic_prev[0]) * 60
    _traffic_prev = (now, total)
    return {"kind": "requests", "per_min": None if rate is None else round(rate, 1),
            "concurrent": int(conc), "total": int(total)}


# ---------------------------------------------------------------- usage AI

def usage():
    """Dòng mới nhất của mỗi login trong usage-history.jsonl của Jarvis Studio."""
    f = os.path.join(JARVIS_DATA, "usage-history.jsonl")
    latest = {}
    try:
        with open(f, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 128 * 1024))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if isinstance(j, dict) and j.get("login"):
            latest[j["login"]] = j
    out = []
    for login, j in latest.items():
        out.append({"login": login, "session": j.get("session"), "week": j.get("week"),
                    "weekReset": (j.get("weekReset") or 0) / 1000 or None,
                    "sessionReset": (j.get("sessionReset") or 0) / 1000 or None,
                    "t": (j.get("t") or 0) / 1000})
    out.sort(key=lambda x: -(x["week"] or 0))
    return out


PROVIDER_NAMES = {"claude": "Claude", "codex": "ChatGPT", "gemini": "Gemini", "grok": "Grok"}


def providers():
    """Tài khoản nào đang bị chặn vì hết lượt (provider-fallback.json của Jarvis Studio)."""
    try:
        with open(os.path.join(JARVIS_DATA, "provider-fallback.json"), encoding="utf-8") as fh:
            blocked = (json.load(fh) or {}).get("blocked") or {}
    except (OSError, ValueError):
        blocked = {}
    now = time.time()
    out = []
    for key, name in PROVIDER_NAMES.items():
        until = blocked.get(key)
        until = until / 1000 if isinstance(until, (int, float)) else None
        out.append({"key": key, "name": name, "blocked": bool(until and until > now),
                    "until": until if until and until > now else None})
    return out


# ---------------------------------------------------------------- pin

def _pct(v):
    if v is None:
        return None
    m = re.search(r"(\d+)", str(v))
    return int(m.group(1)) if m else None


def battery_devices():
    """-> (thiết bị có pin, tên mọi thiết bị Bluetooth đang kết nối)"""
    out, connected = {}, []
    # Thiết bị Bluetooth báo pin cho macOS (AirPods, Magic Mouse/Keyboard, một số chuột/bàn phím khác)
    try:
        j = json.loads(subprocess.run(["system_profiler", "-json", "SPBluetoothDataType"],
                                      capture_output=True, text=True, timeout=30).stdout or "{}")
        for sec in j.get("SPBluetoothDataType", []):
            for dev in sec.get("device_connected", []) or []:
                for name, props in dev.items():
                    connected.append(name)
                    levels = {k: _pct(v) for k, v in props.items() if k.startswith("device_batteryLevel")}
                    main = levels.get("device_batteryLevelMain") or levels.get("device_batteryLevel")
                    parts = {"L": levels.get("device_batteryLevelLeft"), "R": levels.get("device_batteryLevelRight"),
                             "Hộp": levels.get("device_batteryLevelCase")}
                    parts = {k: v for k, v in parts.items() if v is not None}
                    pct = main if main is not None else (min(parts.values()) if parts else None)
                    if pct is not None:
                        out[name] = {"name": name, "pct": pct, "parts": parts}
    except Exception:  # noqa: BLE001
        pass
    # ioreg: thiết bị HID có BatteryPercent
    try:
        text = subprocess.run(["ioreg", "-r", "-l", "-k", "BatteryPercent"], capture_output=True,
                              text=True, timeout=15).stdout
        for block in text.split("+-o ")[1:]:
            name = re.search(r'"Product" = "([^"]+)"', block)
            pct = re.search(r'"BatteryPercent" = (\d+)', block)
            if name and pct:
                n = name.group(1)
                if n not in out or out[n]["pct"] is None:
                    out[n] = {"name": n, "pct": int(pct.group(1)), "parts": {}}
    except Exception:  # noqa: BLE001
        pass
    return out, connected


_fb_cache = {"t": 0, "data": None}


def freebuds_battery(run_freebuds, connected_names):
    """Pin FreeBuds qua giao thức Huawei (FreeBudsCtl battery), 5 phút đọc một lần."""
    if not any("freebuds" in n.lower() for n in connected_names):
        _fb_cache["data"] = None
        return None
    if time.time() - _fb_cache["t"] < 300 and _fb_cache["data"]:
        return _fb_cache["data"]
    _fb_cache["t"] = time.time()
    ok, msg = run_freebuds("battery")
    m = re.search(r"PIN(.*)", msg or "")
    if not ok or not m:
        return _fb_cache["data"]
    vals = dict(re.findall(r"(\w+)=(\d+)", m.group(1)))
    parts = {k2: int(vals[k1]) for k1, k2 in (("L", "L"), ("R", "R"), ("C", "Hộp")) if k1 in vals and int(vals[k1]) > 0}
    g = int(vals["G"]) if "G" in vals else (min(parts.values()) if parts else None)
    _fb_cache["data"] = {"name": "HUAWEI FreeBuds", "pct": g, "parts": parts}
    return _fb_cache["data"]


# ---------------------------------------------------------------- vòng lặp

def start(get_settings, run_freebuds=None):
    _load_phone()
    def web_loop():
        hist = {}
        while True:
            s = get_settings()
            sites = []
            for url in s.get("monitor_sites") or ["https://moyarperfume.com"]:
                r = check_site(url, hist.get(url, []))
                hist[url] = r["history"]
                sites.append(r)
            _set("sites", sites)
            try:
                _set("traffic", traffic(s))
            except Exception:  # noqa: BLE001
                pass
            time.sleep(30)

    def slow_loop():
        while True:
            try:
                _set("usage", usage())
                _set("providers", providers())
            except Exception:  # noqa: BLE001
                pass
            try:
                devs, connected = battery_devices()
                if run_freebuds:
                    fb = freebuds_battery(run_freebuds, connected)
                    if fb:
                        devs = {k: v for k, v in devs.items() if "freebuds" not in k.lower()}
                        devs[fb["name"]] = fb
                _set("battery", sorted(devs.values(), key=lambda d: (d["pct"] is None, d["pct"] or 0)))
            except Exception:  # noqa: BLE001
                pass
            time.sleep(60)

    threading.Thread(target=web_loop, daemon=True).start()
    threading.Thread(target=slow_loop, daemon=True).start()
