#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="Shorts Creator"
APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
DMG_PATH="$DIST_DIR/ShortsCreator.dmg"
DESKTOP_DMG="$HOME/Desktop/ShortsCreator.dmg"
STAGING_DIR="$DIST_DIR/dmg_staging"

APP_VERSION="${APP_VERSION:-1.1.0}"
if [[ "${1:-}" == "--version" && -n "${2:-}" ]]; then
  APP_VERSION="${2#v}"
fi

rm -rf "$APP_BUNDLE" "$STAGING_DIR" "$DMG_PATH"
mkdir -p "$APP_BUNDLE/Contents/MacOS" "$APP_BUNDLE/Contents/Resources" "$STAGING_DIR"

# 1. Generate original AppIcon.icns from SVG
ICONSET_DIR="$DIST_DIR/AppIcon.iconset"
rm -rf "$ICONSET_DIR"
mkdir -p "$ICONSET_DIR"

cat > "$DIST_DIR/icon.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0F172A"/>
      <stop offset="100%" stop-color="#1E3A8A"/>
    </linearGradient>
  </defs>
  <rect x="64" y="64" width="896" height="896" rx="210" fill="url(#bg)" stroke="#38BDF8" stroke-width="24"/>
  <rect x="312" y="160" width="400" height="704" rx="56" fill="#0D9488" stroke="#F8FAFC" stroke-width="20"/>
  <polygon points="448,390 448,634 644,512" fill="#FACC15" stroke="#0F172A" stroke-width="20" stroke-linejoin="round"/>
  <circle cx="720" cy="240" r="46" fill="#F59E0B" stroke="#F8FAFC" stroke-width="14"/>
</svg>
SVG

if [[ -f "$ROOT_DIR/desktop_app/icon_1024.png" ]]; then
  cp "$ROOT_DIR/desktop_app/icon_1024.png" "$DIST_DIR/icon_1024.png"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]] && "$ROOT_DIR/.venv/bin/python" -c "import cairosvg" 2>/dev/null; then
  "$ROOT_DIR/.venv/bin/python" -c "
import cairosvg
cairosvg.svg2png(url='$DIST_DIR/icon.svg', write_to='$DIST_DIR/icon_1024.png', output_width=1024, output_height=1024)
"
elif command -v rsvg-convert >/dev/null 2>&1; then
  rsvg-convert -w 1024 -h 1024 "$DIST_DIR/icon.svg" -o "$DIST_DIR/icon_1024.png"
else
  python3 -m pip install --quiet cairosvg
  python3 -c "
import cairosvg
cairosvg.svg2png(url='$DIST_DIR/icon.svg', write_to='$DIST_DIR/icon_1024.png', output_width=1024, output_height=1024)
"
fi

for sz in 16 32 128 256 512; do
  sips -z $sz $sz "$DIST_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_${sz}x${sz}.png" >/dev/null
  sz2=$((sz * 2))
  sips -z $sz2 $sz2 "$DIST_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_${sz}x${sz}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET_DIR" -o "$APP_BUNDLE/Contents/Resources/AppIcon.icns"
rm -rf "$ICONSET_DIR" "$DIST_DIR/icon.svg" "$DIST_DIR/icon_1024.png"

# 2. Compile native macOS SwiftUI + AppKit app (arm64 macOS 13.0+)
swiftc -swift-version 5 -target arm64-apple-macosx13.0 -O \
  "$ROOT_DIR/desktop_app/ShortsCreator.swift" \
  -framework Cocoa \
  -framework SwiftUI \
  -o "$APP_BUNDLE/Contents/MacOS/ShortsCreator"

# 3. Write Info.plist
BAKED_PROJECT_DIR="$ROOT_DIR"
if [[ "${CI:-}" == "true" ]]; then
  BAKED_PROJECT_DIR=""
fi

cat > "$APP_BUNDLE/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>ShortsCreator</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundleIdentifier</key>
  <string>com.local.shortscreator</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>Shorts Creator</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>$APP_VERSION</string>
  <key>CFBundleVersion</key>
  <string>$APP_VERSION</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>ShortsProjectDir</key>
  <string>$BAKED_PROJECT_DIR</string>
</dict>
</plist>
PLIST

# 4. Ad-hoc sign
codesign --force --deep --sign - "$APP_BUNDLE"

# 5. Create compressed DMG with /Applications drag-install link
cp -R "$APP_BUNDLE" "$STAGING_DIR/"
ln -s /Applications "$STAGING_DIR/Applications"

hdiutil create \
  -volname "Shorts Creator" \
  -srcfolder "$STAGING_DIR" \
  -ov \
  -format UDZO \
  "$DMG_PATH" >/dev/null

rm -rf "$STAGING_DIR"

if [[ -z "${CI:-}" && -d "$HOME/Desktop" ]]; then
  cp "$DMG_PATH" "$DESKTOP_DMG"
  echo "Copied DMG to Desktop: $DESKTOP_DMG"
fi

echo "Built app ($APP_VERSION): $APP_BUNDLE"
echo "Built DMG: $DMG_PATH"
