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

# Build Android launcher, adaptive foreground, splash and notification
# assets from the original N-VPN artwork, overwriting upstream placeholder art.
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

# Adaptive launcher background in the N-VPN midnight palette.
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

shield_vector = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="1024" android:viewportHeight="1024">
    <path android:fillColor="#0F766E" android:strokeColor="#34D399"
        android:strokeWidth="34" android:strokeLineJoin="round"
        android:pathData="M512,118 L786,230 L786,480 C786,670 675,818 512,904 C349,818 238,670 238,480 L238,230 Z"/>
    <path android:fillColor="#0B1220"
        android:pathData="M512,247 L685,318 L685,479 C685,606 617,709 512,777 C407,709 339,606 339,479 L339,318 Z"/>
    <path android:fillColor="@android:color/transparent" android:strokeColor="#6EE7B7"
        android:strokeWidth="48" android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M407,505 L479,577 L624,414"/>
</vector>
"""
drawable_dir = android_res / "drawable"
drawable_dir.mkdir(parents=True, exist_ok=True)
(drawable_dir / "neutral_app_icon.xml").write_text(shield_vector, encoding="utf-8")

notification_vector = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF"
        android:pathData="M12,1.5 L21,5.1 V11.2 C21,16.5 17.4,20.5 12,23 C6.6,20.5 3,16.5 3,11.2 V5.1 Z"/>
</vector>
"""
for name in ("neutral_notification_icon.xml", "lantern_notification_icon.xml"):
    (drawable_dir / name).write_text(notification_vector, encoding="utf-8")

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

print("Generated N-VPN Lite launcher, adaptive, splash and notification icons.")
