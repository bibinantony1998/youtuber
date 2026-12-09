#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="Shorts Creator"
APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
DMG_PATH="$DIST_DIR/ShortsCreator.dmg"
DESKTOP_DMG="$HOME/Desktop/ShortsCreator.dmg"
STAGING_DIR="$DIST_DIR/dmg_staging"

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
  <!-- 9:16 Short card inside -->
  <rect x="312" y="160" width="400" height="704" rx="56" fill="#0D9488" stroke="#F8FAFC" stroke-width="20"/>
  <!-- Play triangle -->
  <polygon points="448,390 448,634 644,512" fill="#FACC15" stroke="#0F172A" stroke-width="20" stroke-linejoin="round"/>
  <!-- Accent spark -->
  <circle cx="720" cy="240" r="46" fill="#F59E0B" stroke="#F8FAFC" stroke-width="14"/>
</svg>
SVG

"$ROOT_DIR/.venv/bin/python" -c "
import cairosvg
cairosvg.svg2png(url='$DIST_DIR/icon.svg', write_to='$DIST_DIR/icon_1024.png', output_width=1024, output_height=1024)
"

for sz in 16 32 128 256 512; do
  sips -z $sz $sz "$DIST_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_${sz}x${sz}.png" >/dev/null
  sz2=$((sz * 2))
  sips -z $sz2 $sz2 "$DIST_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_${sz}x${sz}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET_DIR" -o "$APP_BUNDLE/Contents/Resources/AppIcon.icns"
rm -rf "$ICONSET_DIR" "$DIST_DIR/icon.svg" "$DIST_DIR/icon_1024.png"

# 2. Compile native macOS Swift app (explicit macOS 13.0 deployment target)
swiftc -swift-version 5 -target arm64-apple-macosx13.0 -O \
  "$ROOT_DIR/desktop_app/ShortsCreator.swift" \
  -framework Cocoa \
  -o "$APP_BUNDLE/Contents/MacOS/ShortsCreator"

# 3. Write Info.plist with baked-in project directory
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
  <string>1.0.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>ShortsProjectDir</key>
  <string>$ROOT_DIR</string>
</dict>
</plist>
PLIST

# 4. Ad-hoc sign so macOS handles local launches cleanly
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
cp "$DMG_PATH" "$DESKTOP_DMG"

echo "Built app: $APP_BUNDLE"
echo "Built DMG: $DMG_PATH"
echo "Copied DMG to Desktop: $DESKTOP_DMG"
