#!/bin/bash
set -euo pipefail
resources="$(cd "$(dirname "$0")" && pwd -P)"
root="${SOFTVIET_HOME:-$HOME/Library/Application Support/Soft Viet Studio}"
[[ "$(uname -s)" == Darwin ]] || { echo "Chỉ hỗ trợ macOS."; exit 1; }
[[ -d "$root" && ! -L "$root" ]] || { echo "Không tìm được cài đặt an toàn; không dọn."; exit 2; }
root="$(cd "$root" && pwd -P)"
[[ ! -L "$root/versions" && ! -L "$root/data" && -f "$root/current" && ! -L "$root/current" ]] || { echo "Không xác minh được cài đặt; không dọn."; exit 2; }
IFS= read -r current < "$root/current"
[[ "$current" == "$root/versions/$(basename "$current")" && -d "$current" && ! -L "$current" && -f "$current/version" && ! -L "$current/version" && -x "$current/venv/bin/python" ]] || { echo "Không có phiên bản đang dùng đã xác minh."; exit 2; }
case "$(cat "$current/version")" in
 2.5.1-macos|2.5.2-macos|2.5.3-macos|2.6.4-macos) ;;
 *) echo "Cập nhật lên 2.5.1 trở lên trước khi dọn; không xóa bản cũ không có dấu nhận dạng."; exit 2;;
esac
# No parameters: list only. To delete, run this command with --delete NAME;
# maintenance.py requires the exact manual confirmation in the Terminal.
exec "$current/venv/bin/python" "$resources/maintenance.py" --root "$root" "$@"
