#!/bin/bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd -P)"
output="${1:-$repo/dist-macos}"
mkdir -p "$output"
output="$(cd "$output" && pwd -P)"
stage="$(mktemp -d "$output/build-XXXXXXXX")"
app="$stage/Soft Viet Studio.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources/app"
python3 "$repo/macos/prepare_payload.py" "$app/Contents/Resources/app"
cp "$repo/macos/launcher.sh" "$app/Contents/MacOS/SoftVietStudio"
cp "$repo/macos/install.command" "$repo/macos/maintenance.command" "$repo/macos/maintenance.py" "$repo/macos/python-runtime.json" "$repo/macos/pip-bootstrap.lock.txt" "$app/Contents/Resources/"
chmod +x "$app/Contents/MacOS/SoftVietStudio" "$app/Contents/Resources/install.command" "$app/Contents/Resources/maintenance.command"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>SoftVietStudio</string>
<key>CFBundleIdentifier</key><string>vn.softviet.studio</string>
<key>CFBundleName</key><string>Soft Việt Studio</string>
<key>CFBundleDisplayName</key><string>Soft Việt Studio</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>2.6.3</string>
<key>CFBundleVersion</key><string>2.6.3.1</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSHumanReadableCopyright</key><string>Copyright 2026 Soft Việt Digital</string>
</dict></plist>
PLIST
iconset="$stage/AppIcon.iconset"; mkdir "$iconset"
logo="$app/Contents/Resources/app/studio-assets/softviet-logo.png"
for size in 16 32 128 256 512; do
 /usr/bin/sips -z "$size" "$size" "$logo" --out "$iconset/icon_${size}x${size}.png" >/dev/null
 twice=$((size*2))
 /usr/bin/sips -z "$twice" "$twice" "$logo" --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done
/usr/bin/iconutil -c icns "$iconset" -o "$app/Contents/Resources/AppIcon.icns"
/usr/bin/plutil -lint "$app/Contents/Info.plist"
bash -n "$app/Contents/MacOS/SoftVietStudio"
bash -n "$app/Contents/Resources/install.command"
bash -n "$app/Contents/Resources/maintenance.command"
/usr/bin/codesign --force --sign - "$app"
/usr/bin/codesign --verify --strict --verbose=2 "$app"
# Copy app to the final staging path; content is relocatable until first launch.
final="$output/Soft Viet Studio.app"
[[ ! -e "$final" ]] || { echo "Output app already exists"; exit 1; }
mv "$app" "$final"
dmgroot="$(mktemp -d "$output/dmg-XXXXXXXX")"
cp -R "$final" "$dmgroot/Soft Viet Studio.app"
ln -s /Applications "$dmgroot/Applications"
cp "$repo/macos/HUONG-DAN-MACOS.txt" "$dmgroot/"
hdiutil create -srcfolder "$dmgroot" -volname "Soft Viet Studio 2.6.3" -format UDZO -fs HFS+ "$output/SoftViet-Studio-2.6.3-macOS.dmg"
hdiutil verify "$output/SoftViet-Studio-2.6.3-macOS.dmg"
(cd "$output" && shasum -a 256 SoftViet-Studio-2.6.3-macOS.dmg > SHA256SUMS-macOS.txt)
