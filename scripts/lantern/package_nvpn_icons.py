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

# Generate every Android launcher and system icon from the exact N-VPN
# artwork. Android notification resources use a white silhouette of that mark.
android_res = app / "android" / "app" / "src" / "main" / "res"
full_icon = Image.open(assets / "nvpn_app_icon.png").convert("RGBA")
adaptive_icon = Image.open(assets / "nvpn_adaptive_foreground.png").convert("RGBA")

for density, scale in (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4)):
    launcher_size = int(round(48 * scale))
    adaptive_size = int(round(108 * scale))
    app_size = int(round(64 * scale))
    splash_size = int(round(160 * scale))
    mipmap = android_res / f"mipmap-{density}"
    drawable = android_res / f"drawable-{density}"
    mipmap.mkdir(parents=True, exist_ok=True)
    drawable.mkdir(parents=True, exist_ok=True)

    full_icon.resize((launcher_size, launcher_size), Image.Resampling.LANCZOS).save(
        mipmap / "ic_launcher.png", format="PNG"
    )
    full_icon.resize((launcher_size, launcher_size), Image.Resampling.LANCZOS).save(
        mipmap / "ic_launcher_round.png", format="PNG"
    )
    adaptive_icon.resize((adaptive_size, adaptive_size), Image.Resampling.LANCZOS).save(
        mipmap / "ic_launcher_foreground.png", format="PNG"
    )
    full_icon.resize((app_size, app_size), Image.Resampling.LANCZOS).save(
        drawable / "app_icon.webp", format="WEBP", quality=92, method=6
    )
    full_icon.resize((splash_size, splash_size), Image.Resampling.LANCZOS).save(
        drawable / "splash_logo.png", format="PNG"
    )

# Preserve Android's adaptive-icon resource contract and replace its layers.
anydpi = android_res / "mipmap-anydpi-v26"
anydpi.mkdir(parents=True, exist_ok=True)
adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome"/>
</adaptive-icon>
"""
(anydpi / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
(anydpi / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")

values_dir = android_res / "values"
values_dir.mkdir(parents=True, exist_ok=True)
(values_dir / "ic_launcher_background.xml").write_text(
    """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#0B1220</color>
</resources>
""",
    encoding="utf-8",
)

monochrome = Image.new("RGBA", adaptive_icon.size, (255, 255, 255, 0))
monochrome.putalpha(adaptive_icon.getchannel("A"))
monochrome.resize((512, 512), Image.Resampling.LANCZOS).save(
    anydpi / "ic_launcher_monochrome.png", format="PNG"
)

drawable_dir = android_res / "drawable"
drawable_dir.mkdir(parents=True, exist_ok=True)
# Replace neutral/placeholder fallback with the same N-VPN logo.
(drawable_dir / "neutral_app_icon.xml").unlink(missing_ok=True)
full_icon.save(drawable_dir / "neutral_app_icon.png", format="PNG")

# Android notifications use a white, transparent glyph derived from the N-VPN mark.
notification = Image.new("RGBA", adaptive_icon.size, (255, 255, 255, 0))
notification.putalpha(adaptive_icon.getchannel("A"))
for old in ("neutral_notification_icon.xml", "lantern_notification_icon.xml"):
    (drawable_dir / old).unlink(missing_ok=True)
notification.save(drawable_dir / "neutral_notification_icon.png", format="PNG")
notification.save(drawable_dir / "lantern_notification_icon.png", format="PNG")

neutral_banner = """<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item>
        <shape android:shape="rectangle">
            <solid android:color="#0B1220" />
            <size android:width="320dp" android:height="180dp" />
        </shape>
    </item>
    <item android:width="120dp" android:height="120dp"
        android:drawable="@drawable/neutral_app_icon" android:gravity="center" />
</layer-list>
"""
(drawable_dir / "neutral_tv_banner.xml").write_text(neutral_banner, encoding="utf-8")

print("Generated N-VPN Lite app, adaptive, splash and notification icons.")
