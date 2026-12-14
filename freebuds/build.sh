#!/bin/bash
# Biên dịch FreeBudsCtl.app (cần Command Line Tools: xcode-select --install)
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP="$DIR/FreeBudsCtl.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleIdentifier</key><string>com.phonedeck.freebudsctl</string>
  <key>CFBundleName</key><string>FreeBudsCtl</string>
  <key>CFBundleExecutable</key><string>FreeBudsCtl</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSUIElement</key><true/>
  <key>LSBackgroundOnly</key><true/>
  <key>NSBluetoothAlwaysUsageDescription</key><string>PhoneDeck cần Bluetooth để đổi chế độ chống ồn của tai nghe.</string>
  <key>NSBluetoothPeripheralUsageDescription</key><string>PhoneDeck cần Bluetooth để đổi chế độ chống ồn của tai nghe.</string>
</dict>
</plist>
PL
swiftc -O "$DIR/freebuds/main.swift" -o "$APP/Contents/MacOS/FreeBudsCtl" -framework IOBluetooth
codesign --force --sign - "$APP" >/dev/null 2>&1 || true
echo "Đã build $APP"
