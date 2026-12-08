#!/bin/sh
# Rebuild favicon.ico and apple-touch-icon.png from favicon.svg (and tools/favicon-16.svg for the 16px size).
# Renders with headless Chrome, then packs the .ico with Pillow from the project venv.
set -e
cd "$(dirname "$0")/.."
CHROME=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
T=$(mktemp -d)
sed 's/ rx="14"//' favicon.svg > "$T/square.svg"   # iOS rounds the corners itself
cp favicon.svg "$T/round.svg"; cp tools/favicon-16.svg "$T/small.svg"
for n in small:16 round:32 round:48 square:180; do
  f=${n%%:*}; z=${n##*:}
  printf '<html><body style="margin:0"><img src="%s.svg" width="%s" height="%s" style="display:block"></body></html>' "$f" "$z" "$z" > "$T/$f$z.html"
  "$CHROME" --headless --disable-gpu --hide-scrollbars --default-background-color=00000000 \
    --force-device-scale-factor=1 --window-size="$z,$z" --screenshot="$T/$f$z.png" "file://$T/$f$z.html" >/dev/null 2>&1
done
.venv/bin/python -I - "$T" <<'PY'
import sys
from PIL import Image
t = sys.argv[1]
ims = [Image.open(f"{t}/{n}.png").convert("RGBA") for n in ("small16", "round32", "round48")]
ims[2].save("favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=ims[:2])
Image.open(f"{t}/square180.png").convert("RGB").save("apple-touch-icon.png", optimize=True)
print("favicon.ico, apple-touch-icon.png")
PY
