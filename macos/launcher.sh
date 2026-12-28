#!/bin/bash
set -euo pipefail
contents="$(cd "$(dirname "$0")/.." && pwd -P)"
resources="$contents/Resources"
root="${SOFTVIET_HOME:-$HOME/Library/Application Support/Soft Viet Studio}"
current=""
version=""
if [[ -d "$root" && ! -L "$root" ]]; then
 root="$(cd "$root" && pwd -P)"
 if [[ ! -L "$root/versions" && ! -L "$root/data" && -f "$root/current" && ! -L "$root/current" ]]; then
  IFS= read -r current < "$root/current" || true
 fi
fi
if [[ "$current" == "$root/versions/$(basename "$current")" && -d "$current" && ! -L "$current" && -x "$current/venv/bin/python" && -f "$current/app/vieneu_studio.py" && -f "$current/kokoro-path" && ! -L "$current/kokoro-path" && -f "$current/version" && ! -L "$current/version" ]]; then
 IFS= read -r version < "$current/version" || true
fi
launch_current() {
 IFS= read -r kokoro < "$current/kokoro-path" || true
 case "${kokoro:-}" in "$root/versions/"*/kokoro)
  owner="$(dirname "$kokoro")"
  if [[ "$owner" != "$root/versions/$(basename "$owner")" || -L "$owner" || -L "$kokoro" || ! -d "$kokoro" || "$(cd "$kokoro" && pwd -P)" != "$kokoro" ]]; then kokoro="$current/kokoro-unavailable"; fi ;;
 *) kokoro="$current/kokoro-unavailable";;
 esac
 export KOKORO_DATA_DIR="$kokoro"
 exec "$current/venv/bin/python" "$current/app/vieneu_studio.py" --device cpu --data-dir "$root/data" --kokoro-data-dir "$kokoro"
}
if [[ "$version" == "2.6.3-macos" ]]; then launch_current; fi
if [[ "$version" == "2.5.0-macos" || "$version" == "2.5.1-macos" || "$version" == "2.5.2-macos" || "$version" == "2.5.3-macos" ]]; then
 decision="$(/usr/bin/osascript -e 'button returned of (display dialog "Có bản Soft Việt Studio 2.6.3. Bản đang sử dụng và dữ liệu vẫn được giữ nguyên nếu cập nhật chưa hoàn tất." buttons {"Hủy", "Mở bản cũ", "Cập nhật"} default button "Cập nhật" cancel button "Hủy" with title "Soft Việt Studio")' || true)"
 case "$decision" in
  "Mở bản cũ") launch_current ;;
  "Cập nhật") ;;
  *) exit 0 ;;
 esac
else
 # Clean install path; no existing valid version is executed.
 /usr/bin/osascript -e 'display dialog "Lần đầu cần Internet để tải và kiểm thử Python, VieNeu-TTS và (tùy chọn) Kokoro. Toàn bộ dữ liệu và giọng đọc được lưu trên máy." buttons {"Hủy", "Cài đặt"} default button "Cài đặt" cancel button "Hủy" with title "Soft Việt Studio"' >/dev/null || exit 0
fi
/usr/bin/osascript - "$resources/install.command" <<'APPLESCRIPT'
on run argv
  set installerPath to item 1 of argv
  tell application "Terminal"
    activate
    do script "/bin/bash " & quoted form of installerPath
  end tell
end run
APPLESCRIPT
