#!/bin/bash
# helper.sh --build | check | key COMBO | click X Y
# Build (khi cần) và chạy PhoneDeckHelper.app qua "open" để dùng quyền Accessibility của chính app đó.
cd "$(dirname "$0")" || exit 1
APP="$PWD/PhoneDeckHelper.app"
BIN="$APP/Contents/MacOS/PhoneDeckHelper"
build() {
  # Chỉ build lại khi mã nguồn đổi (build lại thì phải bật quyền Accessibility lại)
  SUM=$(shasum helper.swift | cut -d' ' -f1)
  [ -x "$BIN" ] && [ "$(cat "$APP/.srchash" 2>/dev/null)" = "$SUM" ] && return 0
  rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS"
  cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>com.phonedeck.helper</string>
  <key>CFBundleName</key><string>PhoneDeckHelper</string>
  <key>CFBundleExecutable</key><string>PhoneDeckHelper</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PL
  swiftc -O helper.swift -o "$BIN" || return 1
  codesign --force --sign - "$APP" >/dev/null 2>&1
  echo "$SUM" > "$APP/.srchash"
}
build >&2 || { echo "Không build được PhoneDeckHelper"; exit 1; }
[ "$1" = "--build" ] && exit 0
OUT=$(mktemp)
open -W -n -g "$APP" --stdout "$OUT" --stderr "$OUT" --args "$@" 2>/dev/null
# "open -W" đôi khi trả về sớm khi app chạy quá nhanh -> chờ app ghi kết quả (tối đa 5s)
for _ in $(seq 50); do [ -s "$OUT" ] && break; sleep 0.1; done
sleep 0.05
cat "$OUT"
grep -q "^OK" "$OUT"; RC=$?
rm -f "$OUT"
exit $RC
