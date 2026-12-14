#!/bin/bash
# Cho phép nút "Reset Bluetooth" chạy KHÔNG cần mật khẩu.
# Chỉ mở đúng 2 lệnh dưới đây, không lệnh nào khác.
set -e
U="$(id -un)"
FILE=/etc/sudoers.d/phonedeck
TMP=$(mktemp)
cat > "$TMP" <<SUDO
# PhoneDeck: nút Reset Bluetooth
$U ALL=(root) NOPASSWD: /bin/rm -f /Library/Preferences/com.apple.Bluetooth.plist, /usr/bin/pkill bluetoothd
SUDO
sudo visudo -cf "$TMP" >/dev/null
sudo install -m 0440 -o root -g wheel "$TMP" "$FILE"
rm -f "$TMP"
echo "Xong. Nút Reset Bluetooth sẽ không hỏi mật khẩu nữa."
echo "Muốn gỡ: sudo rm $FILE"
