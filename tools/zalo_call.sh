#!/bin/bash
# zalo_call.sh right|left : bấm nút nghe (right) / từ chối (left) trên cửa sổ cuộc gọi Zalo
# Mọi lần chạy đều ghi log vào zalo-call.log (xem từ iPhone bằng nút "Xem log")
cd "$(dirname "$0")" || exit 1
LOG=../zalo-call.log
{
  echo "===== $(date '+%F %T') nút: $1"
  osascript zalo_windows.applescript 2>&1
} >> "$LOG"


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
R=$(./helper.sh click $POS 2>&1); echo "$R" >> "$LOG"
if echo "$R" | grep -q "CHƯA CÓ QUYỀN"; then
  echo "Cần bật quyền: System Settings > Privacy & Security > Accessibility > PhoneDeckHelper"
  exit 1
fi
sleep 0.8
echo "sau khi click: $(osascript zalo_windows.applescript 2>&1 | grep ZaloCall)" >> "$LOG"
echo "Đã bấm"
