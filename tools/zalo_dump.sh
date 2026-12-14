#!/bin/bash
# Chạy nền: chụp màn hình + ghi cây giao diện Zalo vào zalo-dump.txt (tối đa 120 giây)
cd "$(dirname "$0")/.." || exit 1
screencapture -x zalo-call.png
echo "Bắt đầu $(date)" > zalo-dump.txt
osascript tools/zalo_dump.applescript 2>> zalo-dump.txt &
PID=$!
( sleep 120; kill $PID 2>/dev/null && echo "HẾT GIỜ (120s)" >> zalo-dump.txt ) &
wait $PID
echo "Kết thúc $(date)" >> zalo-dump.txt
