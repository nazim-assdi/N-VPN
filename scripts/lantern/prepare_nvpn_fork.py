#!/usr/bin/env python3
"""Prepare a pinned Lantern/Radiance source checkout as an N-VPN build.

This is a build-time overlay. It edits only the checked-out git submodules in
the CI workspace; it never commits into or rewrites upstream source history.
The upstream Dart package name and internal Kotlin namespace remain unchanged
because they are referenced throughout the source and generated FFI bindings.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LANTERN_COMMIT = "00623a7997d0b22aa2a34fb5a8951523eac143c9"
RADIANCE_COMMIT = "de2b85ca383875771fb9ece0396f9af6ac6ecc66"
REPOSITORY_URL = "https://github.com/nazim-assdi/N-VPN"
API_PLACEHOLDER = "https://api.nvpn.invalid"

class PrepareError(RuntimeError):
    pass

def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode:
        raise PrepareError(f"git {' '.join(args)} failed in {repo}: {result.stderr.strip()}")
    return result.stdout.strip()

def require_pin(path: Path, expected: str, label: str) -> None:
    if not path.is_dir():
        raise PrepareError(f"{label} source is missing: {path}. Run git submodule update --init --recursive.")
    actual = run_git(path, "rev-parse", "HEAD")
    if actual != expected:
        raise PrepareError(f"{label} must be pinned to {expected}; found {actual}")

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise PrepareError(f"Required upstream file is missing: {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count == 0:
        if new in content:
            return  # idempotent
        raise PrepareError(f"Could not find expected {label} marker in {path}")
    if count != 1:
        raise PrepareError(f"Expected one {label} marker in {path}, found {count}")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

def replace_pattern(path: Path, pattern: str, replacement: str, label: str) -> None:
    content = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.MULTILINE)
    if count == 0:
        if re.search(replacement, content, flags=re.MULTILINE):
            return
        raise PrepareError(f"Could not find expected {label} in {path}")
    path.write_text(updated, encoding="utf-8")

def patch_go_module(lantern: Path) -> None:
    path = lantern / "go.mod"
    text = path.read_text(encoding="utf-8")
    active = "replace github.com/getlantern/radiance => ../radiance"
    if active in text:
        return
    commented = "// " + active
    if commented in text:
        text = text.replace(commented, active, 1)
    else:
        text += "\n\n" + active + "\n"
    path.write_text(text, encoding="utf-8")

def patch_radiance_endpoints(radiance: Path) -> None:
    path = radiance / "common" / "constants.go"
    text = path.read_text(encoding="utf-8")
    replacements = {
        'ProServerURL      = "https://api.getiantem.org"':
            f'ProServerURL      = "{API_PLACEHOLDER}/pro-server"',
        'StageProServerURL = "https://api.staging.iantem.io/pro-server"':
            f'StageProServerURL = "{API_PLACEHOLDER}/pro-server"',
        'BaseURL           = "https://df.iantem.io/api/v1"':
            f'BaseURL           = "{API_PLACEHOLDER}/v1"',
        'StageBaseURL      = "https://api.staging.iantem.io/v1"':
            f'StageBaseURL      = "{API_PLACEHOLDER}/v1"',
    }
    for old, new in replacements.items():
        if old in text:
            text = text.replace(old, new, 1)
        elif new not in text:
            raise PrepareError(f"Could not isolate upstream service endpoint in {path}: {old}")
    path.write_text(text, encoding="utf-8")

def patch_app_urls(lantern: Path) -> None:
    path = lantern / "lib" / "core" / "common" / "app_urls.dart"
    pairs = [
        ("https://lantern.io/forums", REPOSITORY_URL + "/issues"),
        ("https://support.lantern.io", REPOSITORY_URL + "/issues"),
        ("https://github.com/getlantern/lantern-server-manager",
         REPOSITORY_URL + "/blob/main/docs/FIRST_GATEWAY_SETUP.md"),
        ("https://github.com/getlantern/lantern", REPOSITORY_URL),
        ("https://lantern.io", REPOSITORY_URL),
        ("faq = '$lanternOfficial/faq'", "faq = '$lanternOfficial/blob/main/README.md'"),
        ("privacyPolicy = '$lanternOfficial/privacy'", "privacyPolicy = '$lanternOfficial/blob/main/docs/PRIVACY_POLICY.md'"),
        ("termsOfService = '$lanternOfficial/terms'", "termsOfService = '$lanternOfficial/blob/main/docs/TERMS_OF_SERVICE.md'"),
        ("downloadAndroid = '$lanternOfficial/download?os=android'", "downloadAndroid = '$lanternOfficial/releases'"),
        ("downloadWindows = '$lanternOfficial/download?os=windows'", "downloadWindows = '$lanternOfficial/releases'"),
        ("downloadIos = '$lanternOfficial/download?os=ios'", "downloadIos = '$lanternOfficial/releases'"),
        ("downloadMac = '$lanternOfficial/download?os=mac'", "downloadMac = '$lanternOfficial/releases'"),
        ("downloadLinux = '$lanternOfficial/download?os=linux'", "downloadLinux = '$lanternOfficial/releases'"),
        ("https://t.me/lantern_official_bot", REPOSITORY_URL + "/issues"),
        ("https://unbounded.lantern.io", REPOSITORY_URL),
        ("https://s3.amazonaws.com/lantern.io/releases/production/latest",
         REPOSITORY_URL + "/releases/latest/download"),
        ("lantern-installer-armv7.apk", "nvpn-installer-armv7.apk"),
        ("lantern-installer.apk", "nvpn-installer.apk"),
        ("lantern-installer.exe", "nvpn-installer.exe"),
        ("lantern-installer.dmg", "nvpn-installer.dmg"),
        ("https://update.getlantern.org/update/lantern", "https://updates.nvpn.invalid/update/nvpn"),
        ("https://update.staging.iantem.io/update/lantern/appcast.xml?channel=beta",
         "https://updates.nvpn.invalid/update/nvpn/appcast.xml?channel=beta"),
        ("https://cloud.digitalocean.com/account/billing", "https://console.hetzner.cloud/"),
    ]
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old in text:
            text = text.replace(old, new)
        elif new not in text:
            raise PrepareError(f"Could not replace upstream app URL in {path}: {old}")
    path.write_text(text, encoding="utf-8")

def patch_android_identity(lantern: Path) -> None:
    gradle = lantern / "android" / "app" / "build.gradle"
    replace_once(gradle, 'packageName                 : "org.getlantern.lantern"',
                 'packageName                 : "com.ntech.nvpn"', "Android app ID")
    replace_once(gradle, 'appName                     : "Lantern"',
                 'appName                     : "N-VPN"', "Android app label")
    replace_once(gradle, 'sessionName                 : "LanternVpn"',
                 'sessionName                 : "NVpn"', "Android VPN session")
    replace_once(gradle, 'appAuthScheme: stealthMode ? "mobileapp" : "lantern"',
                 'appAuthScheme: stealthMode ? "mobileapp" : "nvpn"', "Android auth URI scheme")
    replace_once(lantern / "pubspec.yaml", "description: Lantern",
                 "description: N-VPN · N Tech", "Flutter package description")

    manifest = lantern / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    text = text.replace('android:host="lantern.io"', 'android:host="nvpn.invalid"')
    manifest.write_text(text, encoding="utf-8")

    build_info = lantern / "lib" / "core" / "common" / "app_build_info.dart"
    replace_once(build_info, "defaultValue: 'org.getlantern.lantern'",
                 "defaultValue: 'com.ntech.nvpn'", "Dart Android app ID")
    replace_once(build_info, "defaultValue: 'Lantern'",
                 "defaultValue: 'N-VPN'", "Dart app label")
    replace_once(build_info, "defaultValue: 'LanternVpn'",
                 "defaultValue: 'NVpn'", "Dart VPN session")
    replace_once(build_info, "defaultValue: 'lantern'",
                 "defaultValue: 'nvpn'", "Dart auth URI scheme")

def patch_desktop_branding(lantern: Path) -> None:
    windows = lantern / "windows" / "packaging" / "exe" / "make_config.yaml"
    text = windows.read_text(encoding="utf-8")
    text = text.replace("app_id: 5B599538-42C1-4026-A579-AF079F21A65E",
                        "app_id: 88B40E83-1211-4D29-93A5-43AA8603F42A")
    text = text.replace("display_name: Lantern", "display_name: N-VPN")
    text = text.replace("publisher: getlantern", "publisher: N Tech")
    text = text.replace("publisher_url: https://github.com/getlantern/lantern",
                        f"publisher_url: {REPOSITORY_URL}")
    text = text.replace("install_dir_name: Lantern", "install_dir_name: N-VPN")
    windows.write_text(text, encoding="utf-8")

    runner = lantern / "windows" / "runner" / "main.cpp"
    text = runner.read_text(encoding="utf-8")
    text = text.replace("org.getlantern.lantern.single-instance", "com.ntech.nvpn.client.single-instance")
    text = text.replace("org.getlantern.lantern.window-ready", "com.ntech.nvpn.client.window-ready")
    text = text.replace('window.Create(L"lantern"', 'window.Create(L"N-VPN"')
    runner.write_text(text, encoding="utf-8")

    rc = lantern / "windows" / "runner" / "Runner.rc"
    text = rc.read_text(encoding="utf-8")
    text = text.replace("org.getlantern", "N Tech")
    text = text.replace("getlantern", "N Tech")
    text = text.replace('"lantern"', '"N-VPN"')
    rc.write_text(text, encoding="utf-8")

    deb = lantern / "linux" / "packaging" / "deb" / "make_config.yaml"
    text = deb.read_text(encoding="utf-8")
    text = text.replace("display_name: Lantern", "display_name: N-VPN")
    text = text.replace("package_name: Lantern", "package_name: nvpn")
    text = text.replace("  name: teamlantern\n  email: admin@getlantern.org", "  name: N Tech")
    text = text.replace("  - Lantern", "  - N-VPN")
    text = text.replace("generic_name: Lantern", "generic_name: VPN")
    deb.write_text(text, encoding="utf-8")

    nfpm = lantern / "linux" / "packaging" / "nfpm.yaml"
    text = nfpm.read_text(encoding="utf-8")
    text = text.replace("name: lantern", "name: nvpn", 1)
    text = text.replace("maintainer: teamlantern <admin@getlantern.org>", "maintainer: N Tech")
    text = text.replace("description: Lantern", "description: N-VPN")
    text = text.replace("vendor: teamlantern", "vendor: N Tech")
    text = text.replace("homepage: https://getlantern.org", f"homepage: {REPOSITORY_URL}")
    text = text.replace("license: Other", "license: GPL-3.0")
    nfpm.write_text(text, encoding="utf-8")

    desktop = lantern / "linux" / "packaging" / "desktop" / "lantern.desktop"
    text = desktop.read_text(encoding="utf-8")
    text = text.replace("Name=Lantern", "Name=N-VPN")
    text = text.replace("GenericName=Lantern", "GenericName=VPN")
    text = text.replace("Comment=Lantern Internet Freedom Tool", "Comment=N-VPN secure connection client")
    text = text.replace("Keywords=Lantern;", "Keywords=N-VPN;")
    desktop.write_text(text, encoding="utf-8")

def prepare(root: Path, check_only: bool = False) -> None:
    lantern = root / "third_party" / "lantern"
    radiance = root / "third_party" / "radiance"
    require_pin(lantern, LANTERN_COMMIT, "Lantern")
    require_pin(radiance, RADIANCE_COMMIT, "Radiance")
    if check_only:
        return

    patch_go_module(lantern)
    patch_radiance_endpoints(radiance)
    patch_app_urls(lantern)
    patch_android_identity(lantern)
    patch_desktop_branding(lantern)

    # The upstream pubspec declares app.env as a Flutter asset. Populate only
    # non-secret N-VPN identifiers; no Lantern credentials are copied.
    app_env = lantern / "app.env"
    if not app_env.exists():
        app_env.write_text(
            "MACOS_APP_GROUP=group.com.ntech.nvpn\n"
            "WINDOWS_APP_USER_MODEL_ID=NTech.NVPN\n"
            "WINDOWS_GUID=88B40E83-1211-4D29-93A5-43AA8603F42A\n",
            encoding="utf-8",
        )

    # Preserve upstream license/copyright files exactly; branding is applied
    # only to product-facing metadata and service endpoints.
    if not (lantern / "LICENSE").is_file() or not (radiance / "LICENSE").is_file():
        raise PrepareError("Upstream GPL-3.0 license files are missing")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    try:
        prepare(args.root.resolve(), args.check_only)
    except PrepareError as exc:
        print(f"N-VPN Lantern fork preparation failed: {exc}", file=sys.stderr)
        return 1
    print("N-VPN Lantern/Radiance source pins and product overlay verified.")
    if not args.check_only:
        print("N-VPN branding applied; Lantern production API endpoints are disabled via .invalid hosts.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
