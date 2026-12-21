#!/usr/bin/env python3
from pathlib import Path
import sys

from PIL import Image

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
app = root / "third_party" / "lantern"
assets = app / "assets" / "images"

for stem in ("nvpn_connected", "nvpn_disconnected", "nvpn_alert"):
    source = Image.open(assets / f"{stem}.png").convert("RGBA")
    source.save(assets / f"{stem}.ico", format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])

# Replace the complete macOS AppIcon.appiconset at the dimensions declared by Xcode.
macos_set = app / "macos" / "Runner" / "Assets.xcassets" / "AppIcon.appiconset"
if macos_set.is_dir():
    for size in (16, 32, 64, 128, 256, 512, 1024):
        image = Image.open(assets / "nvpn_app_icon.png").convert("RGBA")
        image.resize((size, size), Image.Resampling.LANCZOS).save(
            macos_set / f"{size}-mac.png", format="PNG"
        )

# Replace all iPhone/iPad marketing and launcher icon dimensions with the
# original N-VPN vector mark rendered to PNG.
ios_set = app / "ios" / "Runner" / "Assets.xcassets" / "AppIcon.appiconset"
if ios_set.is_dir():
    import json
    contents = json.loads((ios_set / "Contents.json").read_text(encoding="utf-8"))
    for item in contents.get("images", []):
        filename = item.get("filename")
        size = item.get("size")
        scale = item.get("scale")
        if not filename or not size or not scale:
            continue
        width = int(round(float(size.split("x")[0]) * float(scale.replace("x", ""))))
        icon = Image.open(assets / "nvpn_app_icon.png").convert("RGBA")
        icon.resize((width, width), Image.Resampling.LANCZOS).save(
            ios_set / filename, format="PNG"
        )

# The iOS home-screen widget uses a branded mark, not Lantern's wordmark.
widget_set = app / "ios" / "LanternWidget" / "Assets.xcassets" / "LanternLogo.imageset"
if widget_set.is_dir():
    mark = Image.open(assets / "nvpn_app_icon.png").convert("RGBA")
    for scale, size in ((1, 132), (2, 264), (3, 396)):
        mark.resize((size, size), Image.Resampling.LANCZOS).save(
            widget_set / f"logo@{scale}x.png", format="PNG"
        )

# Windows runner's resource file expects a multi-resolution .ico.
windows_png = app / "windows" / "runner" / "resources" / "app_icon.png"
windows_ico = app / "windows" / "runner" / "resources" / "app_icon.ico"
Image.open(windows_png).convert("RGBA").save(
    windows_ico, format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)]
)

# Replace Android launcher icons only where the pinned upstream tree provides
# the mipmap folders. Preserve density-specific dimensions.
android_res = app / "android" / "app" / "src" / "main" / "res"
for density, size in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
    folder = android_res / f"mipmap-{density}"
    if not folder.is_dir():
        continue
    src = Image.open(assets / "nvpn_app_icon.png").convert("RGBA")
    resized = src.resize((size,size), Image.Resampling.LANCZOS)
    for name in ("ic_launcher.png", "ic_launcher_round.png"):
        target = folder / name
        if target.exists():
            resized.save(target, format="PNG")

print("Generated N-VPN ICO and Android mipmap icons.")
