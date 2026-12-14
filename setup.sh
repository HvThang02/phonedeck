#!/bin/bash
# Cài hoặc chuyển PhoneDeck sang chế độ tự cập nhật từ GitHub.
#   curl -fsSL https://raw.githubusercontent.com/HvThang02/phonedeck/main/setup.sh | bash
set -e
REPO="https://github.com/HvThang02/phonedeck.git"
DIR="$HOME/phonedeck"

if ! git --version >/dev/null 2>&1; then
  echo "Cần cài Command Line Tools trước: xcode-select --install"
  exit 1
fi

if [ -d "$DIR/.git" ]; then
  git -C "$DIR" pull -q --ff-only || true
elif [ -d "$DIR" ]; then
  # Thư mục cũ (giải nén từ zip): giữ settings.json để không đổi mã truy cập
  cd "$DIR"
  git init -q
  git remote add origin "$REPO" 2>/dev/null || git remote set-url origin "$REPO"
  git fetch -q origin main
  git reset -q --hard origin/main
  git branch -q -M main
  git branch -q --set-upstream-to=origin/main main
else
  git clone -q "$REPO" "$DIR"
fi

cd "$DIR"
chmod +x *.sh
./install.sh
