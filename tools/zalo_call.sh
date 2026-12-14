#!/bin/bash
# zalo_call.sh right|left : bấm nút nghe (right) / từ chối (left) trên cửa sổ cuộc gọi Zalo
# Mọi lần chạy đều ghi log vào zalo-call.log (xem từ iPhone bằng nút "Xem log")
cd "$(dirname "$0")" || exit 1
LOG=../zalo-call.log
APP="$PWD/PhoneDeckClick.app"
BIN="$APP/Contents/MacOS/PhoneDeckClick"
build() {
  # Chỉ build lại khi mã nguồn đổi (build lại sẽ phải cấp quyền Accessibility lại)
  SUM=$(shasum click.swift | cut -d' ' -f1)
  [ -x "$BIN" ] && [ "$(cat "$APP/.srchash" 2>/dev/null)" = "$SUM" ] && return 0
  rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS"
  cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>com.phonedeck.click</string>
  <key>CFBundleName</key><string>PhoneDeckClick</string>
  <key>CFBundleExecutable</key><string>PhoneDeckClick</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PL
  swiftc -O click.swift -o "$BIN" || return 1
  codesign --force --sign - "$APP" >/dev/null 2>&1
  echo "$SUM" > "$APP/.srchash"
}
if [ "$1" = "--build" ]; then build; exit $?; fi
{
  echo "===== $(date '+%F %T') nút: $1"
  osascript zalo_windows.applescript 2>&1
} >> "$LOG"

build 2>>"$LOG" || { echo "Không build được PhoneDeckClick (xem log)"; exit 1; }

if ! POS=$(osascript zalo_find.applescript "$1" 2>>"$LOG"); then
  screencapture -x ../zalo-call.png
  echo "Không tìm thấy nút -> đã chụp zalo-call.png" >> "$LOG"
  MSG=$(grep -o 'error: .*' "$LOG" | tail -1 | sed 's/error: //; s/ (-[0-9]*)$//')
  echo "${MSG:-Không tìm thấy nút cuộc gọi}"
  exit 1
fi
echo "click tại $POS" >> "$LOG"
# Đưa cửa sổ cuộc gọi lên trước để nhận click
osascript -e 'tell application "System Events" to set frontmost of process "ZaloCall" to true' 2>>"$LOG"
sleep 0.2
# Chạy qua "open" để macOS xét quyền Accessibility cho chính PhoneDeckClick.app
OUT=$(mktemp)
open -W -n -a "$APP" --stdout "$OUT" --stderr "$OUT" --args $POS
cat "$OUT" >> "$LOG"
if grep -q "CHƯA CÓ QUYỀN" "$OUT"; then
  rm -f "$OUT"
  echo "Cần bật quyền: System Settings > Privacy & Security > Accessibility > PhoneDeckClick"
  exit 1
fi
rm -f "$OUT"
sleep 0.8
echo "sau khi click: $(osascript zalo_windows.applescript 2>&1 | grep ZaloCall)" >> "$LOG"
echo "Đã bấm"
