#!/bin/sh
# Build and install a double-clickable AI Humanizer.app that starts the local
# server and opens the UI in your browser.
#
#   ./packaging/macos/install-app.sh
#
# Installs into /Applications when writable, otherwise ~/Applications.
# Override with:  TARGET=~/Desktop ./packaging/macos/install-app.sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
VERSION=$(PYTHONPATH="$ROOT" python3 -c 'import ai_humanizer; print(ai_humanizer.__version__)')

TARGET=${TARGET:-/Applications}
if [ ! -w "$TARGET" ]; then
    TARGET="$HOME/Applications"
    mkdir -p "$TARGET"
fi
APP="$TARGET/AI Humanizer.app"

echo "installing $APP (ai-humanizer $VERSION)"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

# ---------------------------------------------------------------- icon
ICON_KEY=""
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [ -x "$CHROME" ]; then
    TMP=$(mktemp -d)
    cat > "$TMP/icon.html" <<'HTML'
<!doctype html><html><head><style>
html,body{margin:0;padding:0;background:transparent}
.c{width:1024px;height:1024px;display:flex;align-items:center;justify-content:center}
.tile{width:820px;height:820px;border-radius:184px;
  background:linear-gradient(155deg,#1a2130 0%,#0a0c11 70%);
  box-shadow:inset 0 0 0 3px #2a3244, 0 24px 60px rgba(0,0,0,.45);
  display:flex;align-items:center;justify-content:center}
svg{width:520px;height:520px}
</style></head><body><div class="c"><div class="tile">
<svg viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">
<rect x="4.5" y="4.5" width="23" height="23" rx="6.5" fill="none" stroke="#c8f25a" stroke-width="2.4"/>
<path d="M11 21.8 L14 10.6" stroke="#c8f25a" stroke-width="2.4" stroke-linecap="round"/>
<path d="M18.6 21.8 L21.6 10.6" stroke="#c8f25a" stroke-width="2.4" stroke-linecap="round"/>
<path d="M11.6 17.4 H20.9" stroke="#c8f25a" stroke-width="2.4" stroke-linecap="round"/>
</svg>
</div></div></body></html>
HTML
    "$CHROME" --headless=new --disable-gpu --hide-scrollbars \
        --default-background-color=00000000 --force-device-scale-factor=1 \
        --window-size=1024,1024 --virtual-time-budget=2000 \
        --user-data-dir="$TMP/profile" --screenshot="$TMP/icon.png" \
        "file://$TMP/icon.html" >/dev/null 2>&1 || true

    if [ -f "$TMP/icon.png" ]; then
        mkdir "$TMP/AppIcon.iconset"
        for size in 16 32 128 256 512; do
            double=$((size * 2))
            sips -z "$size" "$size" "$TMP/icon.png" \
                --out "$TMP/AppIcon.iconset/icon_${size}x${size}.png" >/dev/null
            sips -z "$double" "$double" "$TMP/icon.png" \
                --out "$TMP/AppIcon.iconset/icon_${size}x${size}@2x.png" >/dev/null
        done
        if iconutil -c icns "$TMP/AppIcon.iconset" -o "$APP/Contents/Resources/AppIcon.icns" 2>/dev/null; then
            ICON_KEY="<key>CFBundleIconFile</key><string>AppIcon</string>"
        fi
    fi
    rm -rf "$TMP"
fi

# ---------------------------------------------------------------- Info.plist
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>AI Humanizer</string>
    <key>CFBundleDisplayName</key><string>AI Humanizer</string>
    <key>CFBundleIdentifier</key><string>dev.ai-humanizer.launcher</string>
    <key>CFBundleVersion</key><string>${VERSION}</string>
    <key>CFBundleShortVersionString</key><string>${VERSION}</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleExecutable</key><string>AI Humanizer</string>
    <key>CFBundleSignature</key><string>????</string>
    ${ICON_KEY}
    <key>LSMinimumSystemVersion</key><string>11.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>LSUIElement</key><false/>
</dict>
</plist>
PLIST

plutil -lint "$APP/Contents/Info.plist" >/dev/null

# ---------------------------------------------------------------- launcher
cat > "$APP/Contents/MacOS/AI Humanizer" <<'LAUNCHER'
#!/bin/sh
# Starts ai-humanizer on the first unused port at or after $TOPFRAME_PORT and opens
# the UI. If a server is already answering, it just opens the browser.
set -u

ROOT="${TOPFRAME_ROOT:-__ROOT__}"
PORT="${TOPFRAME_PORT:-8765}"
URL="http://127.0.0.1:${PORT}/"

if [ -x "$ROOT/bin/ai-humanizer" ]; then
    RUN="$ROOT/bin/ai-humanizer"
elif command -v ai-humanizer >/dev/null 2>&1; then
    RUN=$(command -v ai-humanizer)
else
    osascript -e 'display alert "ai-humanizer not found" message "The ai-humanizer folder is missing. Re-download the repo or run packaging/macos/install-app.sh again."' >/dev/null 2>&1
    exit 1
fi

healthy() {
    curl -fsS --max-time 1 "${URL}api/health" >/dev/null 2>&1
}

if ! healthy; then
    for candidate in $(seq "$PORT" $((PORT + 10))); do
        if ! curl -fsS --max-time 1 "http://127.0.0.1:${candidate}/api/health" >/dev/null 2>&1; then
            PORT=$candidate
            URL="http://127.0.0.1:${PORT}/"
            break
        fi
    done
    "$RUN" serve --port "$PORT" --no-open >/tmp/ai-humanizer-launch.log 2>&1 &
    i=0
    while [ "$i" -lt 20 ]; do
        sleep 0.25
        healthy && break
        i=$((i + 1))
    done
fi

if ! healthy; then
    osascript -e 'display alert "ai-humanizer could not start" message "Open Terminal and run ~/ai_humanizer/bin/ai-humanizer serve to see the error."' >/dev/null 2>&1
    exit 1
fi

[ "${TOPFRAME_NO_OPEN:-0}" = "1" ] || open "$URL"
exit 0
LAUNCHER

python3 - "$APP/Contents/MacOS/AI Humanizer" "$ROOT" <<PY
import sys
path, root = sys.argv[1], sys.argv[2]
body = open(path, encoding="utf-8").read().replace("__ROOT__", root)
open(path, "w", encoding="utf-8").write(body)
PY

chmod +x "$APP/Contents/MacOS/AI Humanizer"
touch "$APP"
mdimport "$APP" >/dev/null 2>&1 || true

echo "done. open it from Applications or Spotlight."
echo "server log: /tmp/ai-humanizer-launch.log"
echo "stop it with: pkill -f 'ai-humanizer serve'"