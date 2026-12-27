#!/bin/bash
set -euo pipefail
contents="$(cd "$(dirname "$0")/.." && pwd -P)"
resources="$contents/Resources"
root="${SOFTVIET_HOME:-$HOME/Library/Application Support/Soft Viet Studio}"
current=""
if [[ -d "$root" ]]; then root="$(cd "$root" && pwd -P)"; fi
if [[ -f "$root/current" ]]; then IFS= read -r current < "$root/current" || true; fi
case "$current" in "$root/versions/"*) ;; *) current="";; esac
if [[ -n "$current" && -x "$current/venv/bin/python" && -f "$current/app/vieneu_studio.py" && -f "$current/kokoro-path" && -f "$current/version" && "$(cat "$current/version")" == "2.5.0-macos" ]]; then
 IFS= read -r kokoro < "$current/kokoro-path" || true
 case "${kokoro:-}" in "$root/versions/"*) ;; *) kokoro="$current/kokoro-unavailable";; esac
 export KOKORO_DATA_DIR="$kokoro"
 exec "$current/venv/bin/python" "$current/app/vieneu_studio.py" --device cpu --data-dir "$root/data" --kokoro-data-dir "$kokoro"
fi
/usr/bin/osascript - "$resources/install.command" <<'APPLESCRIPT'
on run argv
  set installerPath to item 1 of argv
  display dialog "Lần đầu cần Internet để tải và kiểm thử Python, VieNeu-TTS và (tùy chọn) Kokoro. Toàn bộ dữ liệu và giọng đọc được lưu trên máy." buttons {"Hủy", "Cài đặt"} default button "Cài đặt" cancel button "Hủy" with title "Soft Việt Studio"
  tell application "Terminal"
    activate
    do script "/bin/bash " & quoted form of installerPath
  end tell
end run
APPLESCRIPT
