#!/bin/bash
# zalo_call.sh right|left : bấm nút nghe (right) / từ chối (left) trên popup cuộc gọi Zalo
cd "$(dirname "$0")" || exit 1
LOG=../zalo-call.log
if [ ! -x click ] || [ click.swift -nt click ]; then
  swiftc -O click.swift -o click 2>>"$LOG" || { echo "Không build được tools/click (xem zalo-call.log)"; exit 1; }
fi
POS=$(osascript zalo_find.applescript "$1" 2>>"$LOG") || { tail -1 "$LOG" | sed 's/.*error: //'; exit 1; }
echo "$(date) $1 -> $POS" >> "$LOG"
./click $POS
sleep 0.8
if osascript -e 'tell application "System Events" to exists process "ZaloCall"' 2>/dev/null | grep -q true && \
   [ "$(osascript -e 'tell application "System Events" to count windows of process "ZaloCall"' 2>/dev/null)" != "0" ]; then
  echo "Đã click tại $POS"
else
  echo "Đã click tại $POS (popup đã đóng)"
fi
