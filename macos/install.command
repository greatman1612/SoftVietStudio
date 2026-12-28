#!/bin/bash
set -euo pipefail
umask 077
resources="$(cd "$(dirname "$0")" && pwd -P)"
root="${SOFTVIET_HOME:-$HOME/Library/Application Support/Soft Viet Studio}"
headless=0
[[ "${1:-}" == "--headless" ]] && headless=1
[[ "$(uname -s)" == Darwin ]] || { echo "Chỉ hỗ trợ macOS."; exit 1; }
arch="$(uname -m)"
case "$arch" in arm64|x86_64) ;; *) echo "Kiến trúc chưa hỗ trợ: $arch"; exit 1;; esac
if [[ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" == 1 && "$arch" != arm64 ]]; then
 echo "Máy Apple Silicon cần mở Terminal native arm64, không dùng Rosetta."; exit 1
fi
os_major="$(/usr/bin/sw_vers -productVersion | cut -d. -f1)"
[[ "$os_major" -ge 14 ]] || { echo "Cần macOS Sonoma 14 trở lên."; exit 1; }
[[ ! -L "$root" ]] || { echo "Studio home must not be a symlink."; exit 1; }
mkdir -p "$root"
root="$(cd "$root" && pwd -P)"
[[ ! -L "$root/versions" && ! -L "$root/data" && ! -L "$root/logs" && ! -L "$root/current" && ! -L "$root/previous" ]] || { echo "Studio directories/pointers must not be symlinks."; exit 1; }
mkdir -p "$root/versions" "$root/data" "$root/logs"
[[ ! -L "$root/versions" && ! -L "$root/data" ]] || { echo "Thư mục dữ liệu không được là symlink."; exit 1; }
lock="$root/.setup-lock"
if ! mkdir "$lock" 2>/dev/null; then
 echo "Đang có một lần cài. Nếu đã bị gián đoạn, kiểm tra tiến trình trước khi gỡ khóa: $lock"; exit 1
fi
trap 'rmdir "$lock" 2>/dev/null || true' EXIT
log="$root/logs/setup-$(date +%Y%m%d-%H%M%S)-$$.log"
exec > >(tee -a "$log") 2>&1
trap 'echo "Cài chưa hoàn tất. Bản đang dùng và dữ liệu cũ được giữ. Nhật ký: $log"' ERR
disk_kb="$(df -Pk "$root" | awk 'END {print $4}')"
[[ "$disk_kb" -ge 8388608 ]] || { echo "Cần ít nhất 8 GiB trống để cài phiên bản mới."; exit 1; }
echo "Soft Việt Studio 2.6.3 macOS · $arch · CPU ONNX"
echo "RAM: $(/usr/sbin/sysctl -n hw.memsize) bytes. Nhật ký: $log"
english="${SOFTVIET_INSTALL_ENGLISH:-}"
if [[ -z "$english" && "$headless" == 0 ]]; then
 english="$(/usr/bin/osascript -e 'button returned of (display dialog "Cài thêm 32 lựa chọn giọng tiếng Anh Kokoro? Có thể tải thêm khoảng 350 MB." buttons {"Chỉ tiếng Việt","Cài cả tiếng Anh"} default button "Cài cả tiếng Anh" with title "Soft Việt Studio")' || true)"
 [[ "$english" == "Cài cả tiếng Anh" ]] && english=1 || english=0
fi
english="${english:-0}"
candidate="$(mktemp -d "$root/versions/2.6.3-${arch}-XXXXXXXX")"
case "$candidate" in "$root/versions/"*) ;; *) echo "Đường dẫn cài không hợp lệ"; exit 1;; esac
cp -R "$resources/app" "$candidate/app"
cp "$resources/maintenance.py" "$candidate/maintenance.py"
meta="$resources/python-runtime.json"
/usr/bin/plutil -convert xml1 -o "$candidate/runtime.plist" "$meta"
url="$(/usr/libexec/PlistBuddy -c "Print :$arch:url" "$candidate/runtime.plist")"
sha="$(/usr/libexec/PlistBuddy -c "Print :$arch:sha256" "$candidate/runtime.plist")"
case "$url" in https://github.com/astral-sh/python-build-standalone/releases/download/*) ;; *) echo "Runtime URL không hợp lệ"; exit 1;; esac
echo "[1/5] Tải Python 3.13.18 độc lập, xác thực SHA-256..."
/usr/bin/curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 --connect-timeout 15 --output "$candidate/python.tar.gz" "$url"
echo "$sha  $candidate/python.tar.gz" | /usr/bin/shasum -a 256 -c -
/usr/bin/tar -xzf "$candidate/python.tar.gz" -C "$candidate"
base="$candidate/python/bin/python3.13"
"$base" -c 'import sys,platform,tkinter; assert sys.version_info[:3]==(3,13,18); print(platform.machine(),tkinter.TkVersion)'
echo "[2/5] Cài wheel chính xác theo khóa hash..."
"$base" -m venv "$candidate/venv"
py="$candidate/venv/bin/python"
"$py" -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes -r "$resources/pip-bootstrap.lock.txt"
"$py" -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r "$candidate/app/requirements-macos-$arch.lock.txt"
"$py" -m pip check
"$py" -c 'import importlib.util,tkinter; assert importlib.util.find_spec("torch") is None; print("CPU only; Tk OK")'
export SSL_CERT_FILE="$("$py" -c 'import certifi; print(certifi.where())')"
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1
echo "[3/5] Chuẩn bị model VieNeu đã ghim; kiểm thử preset và clone..."
"$py" "$candidate/app/vieneu_studio.py" --device cpu --data-dir "$root/data" --prepare
"$py" "$candidate/app/vieneu_studio.py" --device cpu --data-dir "$root/data" --smoke
echo "[4/5] Tiếng Anh tùy chọn..."
kokoro="$candidate/kokoro-unavailable"
old=""
if [[ -f "$root/current" ]]; then
 IFS= read -r old < "$root/current" || true
 if [[ "$old" != "$root/versions/$(basename "$old")" || ! -d "$old" || -L "$old" || ! -f "$old/version" || -L "$old/version" || ! -x "$old/venv/bin/python" ]]; then old=""; fi
fi
if [[ -n "$old" && -f "$old/kokoro-path" && ! -L "$old/kokoro-path" ]]; then
 IFS= read -r prior < "$old/kokoro-path" || true
 case "${prior:-}" in "$root/versions/"*/kokoro)
  owner="$(dirname "$prior")"
  if [[ "$owner" == "$root/versions/$(basename "$owner")" && -d "$prior" && ! -L "$prior" && ! -L "$owner" && "$(cd "$prior" && pwd -P)" == "$prior" ]]; then
   if "$py" "$candidate/app/vieneu_studio.py" --data-dir "$root/data" --kokoro-data-dir "$prior" --smoke-english; then kokoro="$prior"; fi
  fi ;;
 esac
fi
if [[ "$kokoro" == "$candidate/kokoro-unavailable" && "$english" == 1 ]]; then
 if "$py" "$candidate/app/vieneu_studio.py" --data-dir "$root/data" --kokoro-data-dir "$candidate/kokoro" --prepare-english && "$py" "$candidate/app/vieneu_studio.py" --data-dir "$root/data" --kokoro-data-dir "$candidate/kokoro" --smoke-english; then
  kokoro="$candidate/kokoro"
 else
  echo "CẢNH BÁO: Kokoro chưa sẵn sàng. Tiếng Việt đã kiểm thử, vẫn có thể sử dụng."
  [[ "${SOFTVIET_REQUIRE_ENGLISH:-0}" == 0 ]] || exit 1
 fi
fi
printf '%s\n' "$kokoro" > "$candidate/kokoro-path"
printf '%s\n' '2.6.3-macos' > "$candidate/version"
printf '{"schema":1,"product":"vn.softviet.studio","release":"2.6.3","arch":"%s","name":"%s","verified":true}\n' "$arch" "$(basename "$candidate")" > "$candidate/.softviet-owned.json"
# Keep the previous verified installation available for manual rollback and maintenance.
# Updating the previous pointer before the atomic current switch is conservative on interruption:
# if activation is interrupted, both pointers may still refer to the old current.
if [[ -n "$old" ]]; then
 printf '%s\n' "$old" > "$root/previous.tmp.$$"
 mv -f "$root/previous.tmp.$$" "$root/previous"
fi
echo "[5/5] Kích hoạt bản đã qua kiểm thử. Bản cũ và data không bị xóa."
printf '%s\n' "$candidate" > "$root/current.tmp.$$"
mv -f "$root/current.tmp.$$" "$root/current"
echo "HOÀN TẤT. Dữ liệu nằm trong $root/data"
if [[ "$headless" == 0 && "${SOFTVIET_NO_REOPEN:-0}" == 0 ]]; then
 /usr/bin/open "$resources/../.." || true
fi
