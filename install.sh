#!/bin/bash
# Cài PhoneDeck chạy nền, tự khởi động cùng Mac.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.phonedeck.server"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

if ! xcrun --find python3 >/dev/null 2>&1 && ! command -v python3 >/dev/null 2>&1; then
  echo "Chưa có Python 3. Chạy: xcode-select --install  rồi chạy lại ./install.sh"
  exit 1
fi
PY="$(xcrun --find python3 2>/dev/null || command -v python3)"
if ! "$PY" -c "print()" >/dev/null 2>&1; then
  echo "Python 3 chưa sẵn sàng. Chạy: xcode-select --install  rồi chạy lại ./install.sh"
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$PY</string><string>$DIR/server.py</string></array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$DIR/phonedeck.log</string>
  <key>StandardErrorPath</key><string>$DIR/phonedeck.log</string>
</dict>
</plist>
PL

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
sleep 2
echo
echo "Đã cài xong. PhoneDeck sẽ tự chạy mỗi khi bật Mac."
grep "Mở trên iPhone" "$DIR/phonedeck.log" | tail -1
echo
echo "Python dùng để chạy: $PY"
echo "-> Cấp quyền cho nó tại: System Settings > Privacy & Security > Accessibility"
echo "   (cần cho các nút gửi phím tắt)."
