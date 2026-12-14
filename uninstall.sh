#!/bin/bash
LABEL="com.phonedeck.server"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
echo "Đã gỡ PhoneDeck khỏi khởi động cùng Mac."
