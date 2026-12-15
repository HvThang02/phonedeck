"""Tạo file Phím tắt iOS (.shortcut) gửi pin iPhone về PhoneDeck.

Phím tắt gồm 2 bước: "Lấy mức pin" -> "Lấy nội dung của URL" /api/phone?...&b=<pin>.
File phải được ký (`shortcuts sign`, có trên macOS 12+) thì iPhone mới cho thêm vào.
"""
import hashlib
import os
import plistlib
import subprocess
import tempfile
import uuid

PARAM_PLACEHOLDER = "￼"  # ký tự chỗ chèn biến trong Phím tắt


def build(base, token, charging, name="iPhone", title="PhoneDeck pin"):
    """base: http://host:port ; charging: True/False/None (None = giữ trạng thái sạc cũ)."""
    u_bat, u_get = str(uuid.uuid4()).upper(), str(uuid.uuid4()).upper()
    prefix = f"{base}/api/phone?t={token}&n={name}"
    if charging is not None:
        prefix += "&c=" + ("1" if charging else "0")
    prefix += "&b="
    pos = len(prefix.encode("utf-16-le")) // 2  # vị trí tính theo UTF-16
    actions = [
        {"WFWorkflowActionIdentifier": "is.workflow.actions.getbatterylevel",
         "WFWorkflowActionParameters": {"UUID": u_bat}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
         "WFWorkflowActionParameters": {
             "UUID": u_get,
             "WFHTTPMethod": "GET",
             "WFURL": {
                 "WFSerializationType": "WFTextTokenString",
                 "Value": {
                     "string": prefix + PARAM_PLACEHOLDER,
                     "attachmentsByRange": {
                         f"{{{pos}, 1}}": {"Type": "ActionOutput", "OutputUUID": u_bat,
                                           "OutputName": "Battery Level"},
                     },
                 },
             },
         }},
    ]
    wf = {
        "WFWorkflowName": title,
        "WFWorkflowClientVersion": "1146.14",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 255, "WFWorkflowIconGlyphNumber": 59511},
        "WFWorkflowImportQuestions": [],
        "WFWorkflowTypes": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowActions": actions,
    }
    return plistlib.dumps(wf, fmt=plistlib.FMT_BINARY)


def signed(base, token, charging, cache_dir, name="iPhone", title="PhoneDeck pin"):
    """Trả về bytes file .shortcut đã ký (có cache). Lỗi -> RuntimeError."""
    raw = build(base, token, charging, name, title)
    key = hashlib.sha256(repr((base, token, charging, name, title)).encode()).hexdigest()[:16]
    os.makedirs(cache_dir, exist_ok=True)
    out = os.path.join(cache_dir, key + ".shortcut")
    if os.path.exists(out) and os.path.getsize(out) > 0:
        with open(out, "rb") as f:
            return f.read()
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.shortcut")
        with open(src, "wb") as f:
            f.write(raw)
        try:
            r = subprocess.run(["/usr/bin/shortcuts", "sign", "--mode", "anyone",
                                "--input", src, "--output", out],
                               capture_output=True, text=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError(f"Không ký được phím tắt: {e}")
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("Không ký được phím tắt: " + (r.stderr or r.stdout).strip()[-300:])
    with open(out, "rb") as f:
        return f.read()
