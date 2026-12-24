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
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LANTERN_COMMIT = "00623a7997d0b22aa2a34fb5a8951523eac143c9"
RADIANCE_COMMIT = "de2b85ca383875771fb9ece0396f9af6ac6ecc66"
SERVER_MANAGER_COMMIT = "6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5"
LANTERN_BOX_COMMIT = "821e13aad98104157686af4cfd8a0b45cfbd9f1d"
REPOSITORY_URL = "https://github.com/nazim-assdi/N-VPN"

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

def enable_local_replace(path: Path, active: str) -> None:
    text = path.read_text(encoding="utf-8")
    commented = "// " + active
    if commented in text:
        text = text.replace(commented, active, 1)
    elif active not in text.splitlines():
        text += "\n\n" + active + "\n"
    path.write_text(text, encoding="utf-8")

def patch_go_module(lantern: Path) -> None:
    enable_local_replace(
        lantern / "go.mod",
        "replace github.com/getlantern/radiance => ../radiance",
    )

def patch_server_manager_go_module(manager: Path) -> None:
    enable_local_replace(
        manager / "go.mod",
        "replace github.com/getlantern/lantern-box => ../lantern-box",
    )

def patch_radiance_endpoints(radiance: Path) -> None:
    """Use N-VPN's self-hosted private-server API instead of Lantern's cloud control plane.

    The upstream config-new API issues Lantern's hosted server catalogue and
    account profile. N-VPN does not operate that service, so do not call it or
    point at a fabricated .invalid hostname. Imported N-VPN Server Manager nodes
    are sufficient to connect through Radiance without a hosted config catalogue.
    """
    backend = radiance / "backend" / "radiance.go"
    replace_once(
        backend,
        "settings.ConfigFetchDisabledKey: env.GetBool(env.DisableFetch),",
        "settings.ConfigFetchDisabledKey: true,",
        "N-VPN self-hosted-only config mode",
    )

    # Keep the private-server API retry budget short when a node is offline.
    manager = radiance / "servers" / "manager.go"
    replace_once(
        manager,
        "client.RetryMax = 10\n\tclient.RetryWaitMin = 1 * time.Second\n\tclient.RetryWaitMax = 10 * time.Second",
        "client.RetryMax = 3\n\tclient.RetryWaitMin = 500 * time.Millisecond\n\tclient.RetryWaitMax = 3 * time.Second",
        "N-VPN private-server retry budget",
    )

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
        ("lantern-installer-armv7.apk", "nvpn-lite-installer.apk"),
        ("lantern-installer.apk", "nvpn-lite-installer.apk"),
        ("lantern-installer.exe", "nvpn-lite-installer.exe"),
        ("lantern-installer.dmg", "nvpn-lite-installer.dmg"),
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
    text = text.replace("package_name: Lantern", "package_name: nvpn-lite")
    text = text.replace("  name: teamlantern\n  email: admin@getlantern.org", "  name: N Tech")
    text = text.replace("  - Lantern", "  - N-VPN")
    text = text.replace("generic_name: Lantern", "generic_name: VPN")
    deb.write_text(text, encoding="utf-8")

    nfpm = lantern / "linux" / "packaging" / "nfpm.yaml"
    text = nfpm.read_text(encoding="utf-8")
    text = text.replace("name: lantern", "name: nvpn-lite", 1)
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



def patch_lite_features(lantern: Path) -> None:
    """Expose client-side feature gates in Lite and disable in-app billing."""
    build_info = lantern / "lib" / "core" / "common" / "app_build_info.dart"
    replace_once(build_info, "static const bool enablePayments = !suppressIdentifyingFeatures;",
                 "static const bool enablePayments = false;", "N-VPN payment switch")
    replace_once(build_info, "static const bool enableHelperInvites = !suppressIdentifyingFeatures;",
                 "static const bool enableHelperInvites = false;", "N-VPN helper-invite switch")

    providers = lantern / "lib" / "core" / "extensions" / "ref.dart"
    replace_once(providers,
        """final isUserProProvider = Provider<bool>((ref) {
  return ref.watch(
    homeProvider.select((value) => value.value?.legacyUserData.isPro ?? false),
  );
});""",
        "final isUserProProvider = Provider<bool>((ref) => false);",
        "Lite feature entitlement")
    replace_once(providers,
        """final canSelectServerProvider = Provider<bool>((ref) {
  if (ref.watch(isUserProProvider)) return true;
  final dataCap = ref.watch(dataCapInfoProvider);
  // AsyncValue.value keeps the previous result while refetching or after an
  // error, which may predate a Pro-to-free downgrade.
  if (dataCap.isLoading || dataCap.hasError) return false;
  return dataCap.value?.enabled == false;
});""",
        "final canSelectServerProvider = Provider<bool>((ref) => true);",
        "Lite server selection")
    replace_once(providers,
        """final isUserExpiredProvider = Provider<bool>((ref) {
  return ref.watch(
    homeProvider.select(
      (value) => value.value?.legacyUserData.isExpired ?? false,
    ),
  );
});""",
        "final isUserExpiredProvider = Provider<bool>((ref) => false);",
        "Lite expired-plan state")
    replace_pattern(providers,
        r"final proRenewalProvider = Provider<ProRenewalInfo>\(\(ref\) \{[\s\S]*?\n\}\);\n",
        "final proRenewalProvider = Provider<ProRenewalInfo>((ref) => ProRenewalInfo.none);\n",
        "Lite renewal notices")

    home = lantern / "lib" / "features" / "home" / "provider" / "home_notifier.dart"
    replace_once(home,
        """    if (!isPro) {
      unawaited(_resetServerLocationIfDataCapped());
    }
""",
        """    // Lite retains the user's selected location locally. Actual profile
    // quota and access policies remain controlled by the service.
""",
        "Lite location retention")

    injection = lantern / "lib" / "core" / "services" / "injection_container.dart"
    replace_once(injection,
        "  if (PlatformUtils.isIOS) {\n    // StoreKit can deliver pending transaction updates at launch;",
        "  if (PlatformUtils.isIOS && AppBuildInfo.enablePayments) {\n    // StoreKit can deliver pending transaction updates at launch;",
        "Lite iOS purchase listener")

    plans = lantern / "lib" / "features" / "plans" / "provider" / "plans_notifier.dart"
    contents = plans.read_text(encoding="utf-8")
    app_build_info_import = "import 'package:lantern/core/common/app_build_info.dart';"
    if app_build_info_import not in contents:
        marker = "import 'package:lantern/core/common/common.dart';"
        if marker not in contents:
            raise PrepareError(f"Cannot add Lite payment flag import: {plans}")
        contents = contents.replace(marker, marker + "\n" + app_build_info_import, 1)
    old = """    if (!isStoreVersion()) {
      return true;
    }"""
    new = """    if (!AppBuildInfo.enablePayments || !isStoreVersion()) {
      return true;
    }"""
    if old in contents:
        contents = contents.replace(old, new, 1)
    elif new not in contents:
        raise PrepareError(f"Could not disable store catalog lookup: {plans}")
    plans.write_text(contents, encoding="utf-8")

    setting = lantern / "lib" / "features" / "setting" / "setting.dart"
    contents = setting.read_text(encoding="utf-8")
    contents = contents.replace("if (userLoggedIn || isUserPro)", "if (isAuthenticated)")
    contents = contents.replace("if (!isStoreVersion()) ...[",
                                "if (AppBuildInfo.enablePayments && !isStoreVersion()) ...[")
    contents = contents.replace("if (canUseStoreBilling() && !isUserPro)",
                                "if (AppBuildInfo.enablePayments && canUseStoreBilling() && !isUserPro)")
    contents = contents.replace("if (isUserPro || isExpired)",
                                "if (AppBuildInfo.enablePayments && (isUserPro || isExpired))")
    if "package:lantern/core/common/app_build_info.dart" not in contents:
        contents = contents.replace(
            "import 'package:lantern/core/common/common.dart';",
            "import 'package:lantern/core/common/common.dart';\nimport 'package:lantern/core/common/app_build_info.dart';", 1)
    setting.write_text(contents, encoding="utf-8")

    account = lantern / "lib" / "features" / "account" / "account.dart"
    contents = account.read_text(encoding="utf-8")
    if "package:lantern/core/common/app_build_info.dart" not in contents:
        contents = contents.replace(
            "import 'package:lantern/core/common/common.dart';",
            "import 'package:lantern/core/common/common.dart';\nimport 'package:lantern/core/common/app_build_info.dart';", 1)
    contents = contents.replace("final isExpired = ref.watch(isUserExpiredProvider);",
        "final isExpired = AppBuildInfo.enablePayments && ref.watch(isUserExpiredProvider);")
    contents = contents.replace("final isPro = ref.watch(isUserProProvider);",
        "final isPro = AppBuildInfo.enablePayments && ref.watch(isUserProProvider);")
    contents = contents.replace("if (isUserFree)", "if (AppBuildInfo.enablePayments && isUserFree)")
    account.write_text(contents, encoding="utf-8")

    # N-VPN private-server mode has no Lantern cloud feature-flag dependency.
    feature_flags = lantern / "lib" / "features" / "home" / "provider" / "feature_flag_notifier.dart"
    replace_once(
        feature_flags,
        """  @override
  Map<String, dynamic> build() {
    fetchFeatureFlags();
    return {};
  }""",
        """  @override
  Map<String, dynamic> build() => const <String, dynamic>{};""",
        "N-VPN local feature flags",
    )



def _replace_between(contents: str, start: str, end: str, replacement: str, path: Path, label: str) -> str:
    a = contents.find(start)
    b = contents.find(end, a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0:
        raise PrepareError(f"Could not find {label} markers in {path}")
    return contents[:a] + replacement + contents[b:]



def patch_nvpn_multi_profile_import(lantern: Path) -> None:
    """Import multiple real tunnel profiles and keep imported locations visible."""
    core = lantern / "lantern-core" / "core.go"
    old_core = """func (lc *LanternCore) AddServersByURL(urls string, _ bool) ([]byte, error) {
	urls = strings.TrimSpace(urls)
	if inv, ok := privateserver.ParseInviteURL(urls); ok {
		if err := privateserver.AddServerManually(inv.IP, inv.Port, inv.Token, inv.Name, true, lc.client, nil); err != nil {
			return nil, err
		}
		return json.Marshal([]string{inv.Name})
	}

	tags, err := lc.serverImporter.AddServersByURL(lc.ctx, []string{urls}, false)
	if err != nil {
		return nil, err
	}

	return json.Marshal(tags)
}"""
    new_core = """func (lc *LanternCore) AddServersByURL(urls string, _ bool) ([]byte, error) {
	urls = strings.ReplaceAll(urls, "\\r\\n", "\\n")
	urls = strings.ReplaceAll(urls, "\\r", "\\n")
	var profiles []string
	for _, line := range strings.Split(urls, "\\n") {
		line = strings.TrimSpace(line)
		if line != "" {
			profiles = append(profiles, line)
		}
	}
	if len(profiles) == 0 {
		return nil, fmt.Errorf("no server profiles were provided")
	}

	// Private-server invitations carry a single server-manager identity. Keep
	// their existing authenticated join flow and don't mix them with raw links.
	if inv, ok := privateserver.ParseInviteURL(profiles[0]); ok {
		if len(profiles) != 1 {
			return nil, fmt.Errorf("private-server invitations must be imported separately")
		}
		if err := privateserver.AddServerManually(inv.IP, inv.Port, inv.Token, inv.Name, true, lc.client, nil); err != nil {
			return nil, err
		}
		return json.Marshal([]string{inv.Name})
	}
	for _, profile := range profiles {
		if _, ok := privateserver.ParseInviteURL(profile); ok {
			return nil, fmt.Errorf("private-server invitations must be imported separately")
		}
	}

	// Radiance parses every supplied URL into a separately selectable outbound.
	// Newlines are the portable clipboard format used by the N-VPN import field.
	tags, err := lc.serverImporter.AddServersByURL(lc.ctx, profiles, false)
	if err != nil {
		return nil, err
	}
	return json.Marshal(tags)
}"""
    replace_once(core, old_core, new_core, "multi-profile tunnel import")

    join = lantern / "lib" / "features" / "private_server" / "join_private_server.dart"
    old_field = """                    autocorrect: false,
                    enableIMEPersonalizedLearning: false,
                    prefixIcon: AppImage(path: AppImagePaths.key),"""
    new_field = """                    autocorrect: false,
                    enableIMEPersonalizedLearning: false,
                    maxLines: 6,
                    keyboardType: TextInputType.multiline,
                    helperText: 'Paste one compatible tunnel link per line to add multiple locations.',
                    prefixIcon: AppImage(path: AppImagePaths.key),"""
    replace_once(join, old_field, new_field, "multi-profile import field")

    selection = lantern / "lib" / "features" / "vpn" / "server_selection.dart"
    old_tile = """  Widget _privateServerTile(Server server, bool isSelected) => AppTile(
    tileKey: Key('server_selection.private_server.\x24{server.tag}'),
    onPressed: () {"""
    new_tile = """  Widget _privateServerTile(Server server, bool isSelected) {
    final locationLabel = server.location.city.isNotEmpty
        ? server.location.city
        : (server.serverIP.isNotEmpty ? server.serverIP : server.tag);
    return AppTile(
    tileKey: Key('server_selection.private_server.\x24{server.tag}'),
    onPressed: () {"""
    replace_once(selection, old_tile, new_tile, "server location fallback tile")
    old_icon = """    icon: Flag(
      countryCode: server.location.countryCode,
      size: const Size(40, 28),
    ),"""
    new_icon = """    icon: server.location.countryCode.isEmpty
        ? AppImage(path: AppImagePaths.location, width: 40, height: 28)
        : Flag(
            countryCode: server.location.countryCode,
            size: const Size(40, 28),
          ),"""
    replace_once(selection, old_icon, new_icon, "server location fallback icon")
    old_subtitle = """        '\x24{server.location.city} - \x24{server.type}',"""
    new_subtitle = """        '$locationLabel - \x24{server.type}',"""
    replace_once(selection, old_subtitle, new_subtitle, "server endpoint fallback label")
    old_end = """    trailing: isSelected ? AppImage(path: AppImagePaths.blot) : null,
  );"""
    new_end = """    trailing: isSelected ? AppImage(path: AppImagePaths.blot) : null,
  );
  }"""
    replace_once(selection, old_end, new_end, "server location tile closure")

    # The pinned upstream Go tests exercise the real core method with a fake
    # Radiance importer; they cover CRLF, blank lines, multiple protocols and
    # the single-invite safety rule without requiring a live VPN node.
    test_path = lantern / "lantern-core" / "nvpn_multi_profile_import_test.go"
    test_content = """package lanterncore

import (
    "context"
    "encoding/json"
    "slices"
    "strings"
    "testing"
)

func TestNVpnMultiProfileImportUsesEachNonEmptyLine(t *testing.T) {
    ctx := t.Context()
    first := "vless://user@example.net:443?security=tls#netherlands"
    second := "hysteria2://password@example.org:443?sni=example.org#singapore"
    payload := "  " + first + "\\r\\n\\n  " + second + "  "
    wantURLs := []string{first, second}
    wantTags := []string{"netherlands", "singapore"}
    calls := 0
    lc := &LanternCore{
        ctx: ctx,
        serverImporter: serverURLImporterFunc(func(gotCtx context.Context, urls []string, skip bool) ([]string, error) {
            calls++
            if gotCtx != ctx {
                t.Error("importer received a different context")
            }
            if !slices.Equal(urls, wantURLs) {
                t.Errorf("imported URLs = %q, want %q", urls, wantURLs)
            }
            if skip {
                t.Error("certificate verification must not be skipped")
            }
            return wantTags, nil
        }),
    }
    data, err := lc.AddServersByURL(payload, true)
    if err != nil {
        t.Fatal(err)
    }
    if calls != 1 {
        t.Fatalf("importer calls = %d, want 1", calls)
    }
    var got []string
    if err := json.Unmarshal(data, &got); err != nil {
        t.Fatal(err)
    }
    if !slices.Equal(got, wantTags) {
        t.Errorf("returned tags = %q, want %q", got, wantTags)
    }
}

func TestNVpnMultiProfileImportRejectsMixedInviteAndProfiles(t *testing.T) {
    lc := &LanternCore{
        ctx: t.Context(),
        serverImporter: serverURLImporterFunc(func(context.Context, []string, bool) ([]string, error) {
            t.Fatal("mixed invite input must be rejected before importing raw profiles")
            return nil, nil
        }),
    }
    payload := "nvpn://private-server?ip=203.0.113.1&port=443&token=secret&name=nl\\n" +
        "vless://user@example.net:443?security=tls"
    _, err := lc.AddServersByURL(payload, false)
    if err == nil || !strings.Contains(err.Error(), "must be imported separately") {
        t.Fatalf("error = %v, want mixed-invite rejection", err)
    }
}
"""
    test_path.write_text(test_content, encoding="utf-8")

def patch_nvpn_lite_ui(lantern: Path) -> None:
    """Keep the app focused on N-VPN's imported private servers."""
    vpn_tab = lantern / "lib" / "features" / "home" / "vpn_tab.dart"
    contents = vpn_tab.read_text(encoding="utf-8")
    marker = "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';"
    if marker not in contents:
        raise PrepareError(f"Cannot add N-VPN UI feature import: {vpn_tab}")
    if "package:lantern/core/common/app_build_info.dart" not in contents:
        contents = contents.replace(
            marker,
            "import 'package:lantern/core/common/app_build_info.dart';\n" + marker,
            1,
        )
    contents = contents.replace(
        "if (!tvShell && ref.watch(personalProxyWaitingProvider))",
        "if (AppBuildInfo.enableHelperInvites && !tvShell && ref.watch(personalProxyWaitingProvider))",
    )
    contents = contents.replace(
        "else if (proBannerShows(ref))",
        "else if (AppBuildInfo.enablePayments && proBannerShows(ref))",
    )
    contents = contents.replace(
        "if (!isUserPro) ...{",
        "if (AppBuildInfo.enablePayments && !isUserPro) ...{",
    )
    contents = contents.replace(
        """        smallScreen &&
        !isUserPro &&
        serverType != ServerLocationType.privateServer;""",
        """        AppBuildInfo.enablePayments &&
        smallScreen &&
        !isUserPro &&
        serverType != ServerLocationType.privateServer;""",
    )
    vpn_tab.write_text(contents, encoding="utf-8")

    # The N-VPN catalogue is built from nodes imported from N-VPN Server Manager.
    selection = lantern / "lib" / "features" / "vpn" / "server_selection.dart"
    contents = selection.read_text(encoding="utf-8")
    contents = _replace_between(
        contents,
        "  Widget _buildBody(\n",
        "  Widget _buildTabs(AvailableServers servers, bool isUserPro) {",
        """  Widget _buildBody(
    AvailableServers servers,
    ServerLocation selected,
    bool isUserPro,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSmartLocation(servers, selected),
        const SizedBox(height: size24),
        const Expanded(child: PrivateServerLocationListView()),
      ],
    );
  }

""",
        selection,
        "private-server-only location picker",
    )
    contents = contents.replace(
        """label: 'setup_private_server'.i18n,
            onPressed: () => context.pushRoute(VPNSetting()),""",
        """label: 'join_a_private_server'.i18n,
            onPressed: () => context.pushRoute(JoinPrivateServer()),""",
        1,
    )
    # N-VPN only joins operator-managed nodes: no Lantern cloud provisioning.
    contents = contents.replace(
        """        AppTile(
          tileKey: const Key('server_selection.setup_private_server'),
          label: 'setup_private_server'.i18n,
          onPressed: () => context.pushRoute(PrivateServerSetup()),
        ),
        const DividerSpace(padding: EdgeInsets.zero),
""",
        "",
    )
    contents = contents.replace(
        """    final invites =
        ref.watch(helperInvitesAvailableProvider) &&
        !PlatformUtils.isTv;""",
        "    const invites = false;",
    )
    # Do not keep background polling or rendering for upstream helper proxies.
    contents = contents.replace(
        """    final hasPersonalProxies = ref.watch(
      helpersProvider.select((s) => s.view.helpers.isNotEmpty),
    );""",
        "    const hasPersonalProxies = false;",
    )
    contents = contents.replace(
        "    final selectedFriend = selected.personalProxyFriendTag;\n",
        "",
    )
    contents = contents.replace(
        """        PersonalProxiesSection(
          selectedFriend: selectedFriend,
          onSelectFriend: (h) => _select(
            ServerLocationType.personalProxy,
            personalProxySelection(h.outboundTag),
            ServerLocation.personalProxy(friendTag: h.outboundTag),
          ),
        ),
""",
        "",
    )
    selection.write_text(contents, encoding="utf-8")

    # Private nodes do not need the four-second global probe-settle wait.
    available = lantern / "lib" / "features" / "vpn" / "provider" / "available_servers_notifier.dart"
    contents = available.read_text(encoding="utf-8")
    contents = _replace_between(
        contents,
        "  Future<void> refreshAvailableServersAfterProbeSettle() async {",
        "  /// A config that drops the personal proxies group refreshes this list;",
        """  Future<void> refreshAvailableServersAfterProbeSettle() async {
    await forceFetchAvailableServers();
  }

""",
        available,
        "private-server list refresh",
    )
    available.write_text(contents, encoding="utf-8")

    # No cloud account/referral/renewal or peer-sharing lifecycle on the VPN home.
    home = lantern / "lib" / "features" / "home" / "home.dart"
    contents = home.read_text(encoding="utf-8")
    contents = _replace_between(
        contents,
        "    // Congratulate the user once per converted referral",
        "    final tabController = useTabController(initialLength: 2);",
        "",
        home,
        "cloud account presentation listener",
    )
    contents = contents.replace(
        "    final shareActive = ref.watch(shareProvider.select((s) => s.active));",
        "    const shareActive = false;",
    )
    contents = contents.replace("    ref.read(shareSnapshotPollingProvider);\n", "")
    contents = contents.replace(
        """        actions: [
          if (isUserPro)
            AppIconButton(
              path: AppImagePaths.accountCircle,
              onPressed: () async {
                final localUser = ref.read(homeProvider).value;
                final userSignedIn = ref.read(appSettingProvider).userLoggedIn;
                await openAccountOrProAccountSetup(
                  context: context,
                  user: localUser,
                  userLoggedIn: userSignedIn,
                );
              },
            )
          // A Pro user signs in through account setup, from the account icon.
          else if (!userLoggedIn)
            AppTextButton(
              label: 'sign_in'.i18n,
              onPressed: () => appRouter.push(const SignInEmail()),
            ),
        ],""",
        "        actions: const <Widget>[],",
    )
    contents = contents.replace(
        """    final userLoggedIn = ref.watch(
      appSettingProvider.select((s) => s.userLoggedIn),
    );
""",
        "",
    )
    contents = _replace_between(
        contents,
        "    // Reconcile the share UI with the backend before anything reads its",
        "    // A device that has used helper invites refreshes them at launch",
        "",
        home,
        "peer-sharing background reconciliation",
    )
    contents = _replace_between(
        contents,
        "    // A device that has used helper invites refreshes them at launch",
        "    // A friend who claimed an invite waits on approval",
        "",
        home,
        "helper invite background refresh",
    )
    contents = re.sub(r"    useHelperApprovalPrompt\([\s\S]*?\n    \);\n", "", contents, count=1)
    contents = re.sub(r"    usePersonalProxiesIntro\([\s\S]*?\n    \);\n", "", contents, count=1)
    contents = _replace_between(
        contents,
        "    // A newly approved pairing this device helps:",
        "    return Scaffold(",
        "",
        home,
        "helper VPN auto-start listener",
    )
    home.write_text(contents, encoding="utf-8")



def patch_nvpn_dashboard_ui(lantern: Path) -> None:
    """Replace the legacy Lantern VPN tab with the N-VPN connection dashboard."""
    vpn_tab = lantern / "lib" / "features" / "home" / "vpn_tab.dart"
    contents = vpn_tab.read_text(encoding="utf-8")
    for marker in (
        "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';",
        "import '../../core/common/common.dart';",
    ):
        if marker not in contents:
            raise PrepareError(f"Cannot add N-VPN dashboard imports: {vpn_tab}")

    imports = [
        "import 'package:lantern/core/models/lantern_status.dart';",
        "import 'package:lantern/features/vpn/provider/available_servers_notifier.dart';",
        "import 'package:lantern/features/vpn/provider/vpn_notifier.dart';",
    ]
    for item in imports:
        if item not in contents:
            contents = contents.replace(
                "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';",
                "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';\n" + item,
                1,
            )

    dashboard = """class VpnTab extends ConsumerWidget {
  const VpnTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final vpnStatus = ref.watch(vpnProvider);
    final serverLocation = ref.watch(serverLocationProvider);
    final availableState = ref.watch(availableServersProvider);
    final servers = availableState.value?.userServers ?? const [];
    final isConnected = vpnStatus == VPNStatus.connected;
    final isConnecting = vpnStatus == VPNStatus.connecting ||
        vpnStatus == VPNStatus.disconnecting;
    final locationType = serverLocation.serverType.toServerLocationType;
    final isSmartLocation = locationType == ServerLocationType.auto;
    final currentLocation = isSmartLocation
        ? ((serverLocation.autoLocation?.displayName.isNotEmpty ?? false)
            ? serverLocation.autoLocation!.displayName
            : 'Fastest available')
        : [
            serverLocation.city,
            serverLocation.country,
          ].where((part) => part.trim().isNotEmpty).join(', ');
    final locationLabel = currentLocation.isEmpty
        ? (serverLocation.serverName.isEmpty
            ? 'Location details unavailable'
            : serverLocation.serverName)
        : currentLocation;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final canvas = isDark ? const Color(0xFF101C26) : const Color(0xFFF2F6F8);
    final surface = isDark ? const Color(0xFF1B2B36) : Colors.white;
    final primaryText = isDark ? const Color(0xFFEAF4F6) : const Color(0xFF142B38);
    final secondaryText = isDark ? const Color(0xFF9FB2BD) : const Color(0xFF647984);
    final statusText = isConnected
        ? 'Protected'
        : vpnStatus == VPNStatus.error
            ? 'Connection error'
            : vpnStatus == VPNStatus.missingPermission
                ? 'VPN permission required'
                : isConnecting
                    ? 'Connecting'
                    : 'Not connected';

    return ColoredBox(
      color: canvas,
      child: SafeArea(
        top: false,
        child: LayoutBuilder(
          builder: (context, constraints) {
            final wide = constraints.maxWidth >= 760;
            return SingleChildScrollView(
              padding: EdgeInsets.fromLTRB(wide ? 30 : 18, 22, wide ? 30 : 18, 30),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 960),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 42,
                            height: 42,
                            decoration: BoxDecoration(
                              color: const Color(0xFF0B5361),
                              borderRadius: BorderRadius.circular(14),
                            ),
                            child: const Icon(
                              Icons.shield_rounded,
                              color: Colors.white,
                              size: 25,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'N-VPN',
                                  style: Theme.of(context).textTheme.titleLarge?.copyWith(
                                    color: primaryText,
                                    fontWeight: FontWeight.w800,
                                    letterSpacing: -0.5,
                                  ),
                                ),
                                Text(
                                  'PRIVATE NETWORK',
                                  style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                    color: secondaryText,
                                    letterSpacing: 1.8,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                            decoration: BoxDecoration(
                              color: isConnected
                                  ? const Color(0xFF153F39)
                                  : (isDark ? const Color(0xFF293B47) : const Color(0xFFE5ECEF)),
                              borderRadius: BorderRadius.circular(30),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Container(
                                  width: 7,
                                  height: 7,
                                  decoration: BoxDecoration(
                                    color: isConnected
                                        ? const Color(0xFF42D6A0)
                                        : const Color(0xFF98AAB4),
                                    shape: BoxShape.circle,
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Text(
                                  statusText,
                                  style: Theme.of(context).textTheme.labelMedium?.copyWith(
                                    color: isConnected
                                        ? const Color(0xFF72E1B5)
                                        : primaryText,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 24),
                      Container(
                        width: double.infinity,
                        padding: EdgeInsets.all(wide ? 30 : 22),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                            colors: [Color(0xFF09283D), Color(0xFF0B5361), Color(0xFF087D82)],
                          ),
                          borderRadius: BorderRadius.circular(28),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF063C4A).withValues(alpha: isDark ? 0.18 : 0.20),
                              blurRadius: 28,
                              offset: const Offset(0, 12),
                            ),
                          ],
                        ),
                        child: Stack(
                          children: [
                            Positioned(
                              right: -18,
                              top: -28,
                              child: Icon(
                                Icons.public_rounded,
                                size: wide ? 190 : 145,
                                color: Colors.white.withValues(alpha: 0.055),
                              ),
                            ),
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    const Icon(Icons.lock_outline_rounded, color: Color(0xFF9EE8D9), size: 17),
                                    const SizedBox(width: 8),
                                    Text(
                                      'SECURE CONNECTION',
                                      style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                        color: const Color(0xFFB7E4E0),
                                        letterSpacing: 1.6,
                                        fontWeight: FontWeight.w800,
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 18),
                                Text(
                                  isConnected
                                      ? 'You are protected'
                                      : isConnecting
                                          ? 'Preparing your tunnel'
                                          : 'Your network, your control',
                                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                                    color: Colors.white,
                                    fontWeight: FontWeight.w800,
                                    letterSpacing: -0.6,
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Text(
                                  isConnected
                                      ? 'N-VPN reports an active encrypted tunnel.'
                                      : 'Connect to an available N-VPN location.',
                                  style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                                    color: const Color(0xFFD0E4E8),
                                  ),
                                ),
                                const SizedBox(height: 26),
                                Center(
                                  child: ConstrainedBox(
                                    constraints: const BoxConstraints(maxWidth: 240),
                                    child: const VPNSwitch(),
                                  ),
                                ),
                                const SizedBox(height: 16),
                                Center(
                                  child: Text(
                                    isConnected ? 'Tap to disconnect' : 'Tap to connect',
                                    style: Theme.of(context).textTheme.labelMedium?.copyWith(
                                      color: const Color(0xFFD0E4E8),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 24),
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Current location',
                              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                color: primaryText,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ),
                          TextButton.icon(
                            onPressed: () => appRouter.push(const ServerSelection()),
                            icon: const Icon(Icons.tune_rounded, size: 18),
                            label: const Text('Change'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      Material(
                        color: surface,
                        borderRadius: BorderRadius.circular(20),
                        child: InkWell(
                          borderRadius: BorderRadius.circular(20),
                          onTap: () => appRouter.push(const ServerSelection()),
                          child: Padding(
                            padding: const EdgeInsets.all(18),
                            child: Row(
                              children: [
                                Container(
                                  width: 52,
                                  height: 52,
                                  decoration: BoxDecoration(
                                    color: isDark ? const Color(0xFF263F4A) : const Color(0xFFE4F2F3),
                                    borderRadius: BorderRadius.circular(16),
                                  ),
                                  child: Icon(
                                    isSmartLocation ? Icons.auto_awesome_rounded : Icons.location_on_rounded,
                                    color: const Color(0xFF0B7480),
                                    size: 27,
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        isSmartLocation ? 'Smart Location' : 'Selected server',
                                        style: Theme.of(context).textTheme.labelMedium?.copyWith(
                                          color: secondaryText,
                                          fontWeight: FontWeight.w600,
                                        ),
                                      ),
                                      const SizedBox(height: 4),
                                      Text(
                                        locationLabel,
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                          color: primaryText,
                                          fontWeight: FontWeight.w800,
                                        ),
                                      ),
                                      const SizedBox(height: 3),
                                      Text(
                                        isSmartLocation
                                            ? 'Chooses the fastest available profile'
                                            : (serverLocation.protocol.isEmpty ? serverLocation.serverName : serverLocation.protocol),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: Theme.of(context).textTheme.bodySmall?.copyWith(color: secondaryText),
                                      ),
                                    ],
                                  ),
                                ),
                                Icon(Icons.chevron_right_rounded, color: secondaryText, size: 26),
                              ],
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(height: 24),
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Your locations',
                              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                color: primaryText,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ),
                          Text(
                            servers.length.toString() + ' available',
                            style: Theme.of(context).textTheme.labelMedium?.copyWith(
                              color: secondaryText,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      if (servers.isEmpty)
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(20),
                          decoration: BoxDecoration(
                            color: surface,
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(
                              color: isDark ? const Color(0xFF344B58) : const Color(0xFFE0E9EC),
                            ),
                          ),
                          child: Column(
                            children: [
                              const Icon(Icons.add_location_alt_outlined, size: 34, color: Color(0xFF0B7480)),
                              const SizedBox(height: 10),
                              Text(
                                'No server profiles added yet',
                                style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                  color: primaryText,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              const SizedBox(height: 5),
                              Text(
                                'Add a server profile or invitation to create a real location in this list.',
                                textAlign: TextAlign.center,
                                style: Theme.of(context).textTheme.bodySmall?.copyWith(color: secondaryText),
                              ),
                            ],
                          ),
                        )
                      else
                        Material(
                          color: surface,
                          borderRadius: BorderRadius.circular(20),
                          child: Column(
                            children: [
                              for (final (index, server) in servers.take(3).indexed) ...[
                                if (index > 0)
                                  Divider(
                                    height: 1,
                                    indent: 70,
                                    color: isDark ? const Color(0xFF344B58) : const Color(0xFFE6ECEF),
                                  ),
                                InkWell(
                                  onTap: () => appRouter.push(const ServerSelection()),
                                  borderRadius: BorderRadius.circular(18),
                                  child: Padding(
                                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                                    child: Row(
                                      children: [
                                        Container(
                                          width: 40,
                                          height: 40,
                                          decoration: BoxDecoration(
                                            color: isDark ? const Color(0xFF263F4A) : const Color(0xFFE4F2F3),
                                            shape: BoxShape.circle,
                                          ),
                                          child: const Icon(Icons.dns_rounded, color: Color(0xFF0B7480), size: 20),
                                        ),
                                        const SizedBox(width: 12),
                                        Expanded(
                                          child: Column(
                                            crossAxisAlignment: CrossAxisAlignment.start,
                                            children: [
                                              Text(
                                                server.tag,
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                                                  color: primaryText,
                                                  fontWeight: FontWeight.w700,
                                                ),
                                              ),
                                              Text(
                                                [
                                                  server.location.city,
                                                  server.location.country,
                                                ].where((part) => part.isNotEmpty).join(', ').isEmpty
                                                    ? 'Location metadata not supplied'
                                                    : [
                                                        server.location.city,
                                                        server.location.country,
                                                      ].where((part) => part.isNotEmpty).join(', '),
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: Theme.of(context).textTheme.bodySmall?.copyWith(color: secondaryText),
                                              ),
                                            ],
                                          ),
                                        ),
                                        Text(
                                          server.type.toUpperCase(),
                                          style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                            color: secondaryText,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                      const SizedBox(height: 14),
                      SizedBox(
                        width: double.infinity,
                        child: OutlinedButton.icon(
                          onPressed: () => appRouter.push(JoinPrivateServer()),
                          icon: const Icon(Icons.add_rounded),
                          label: const Text('Add / import server profiles'),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: const Color(0xFF0B7480),
                            padding: const EdgeInsets.symmetric(vertical: 15),
                            side: const BorderSide(color: Color(0xFF72B7BD)),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      Container(
                        padding: const EdgeInsets.all(15),
                        decoration: BoxDecoration(
                          color: isDark ? const Color(0xFF1B2B36) : const Color(0xFFE8F0F3),
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(Icons.info_outline_rounded, color: secondaryText, size: 19),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'Smart Location ranks profiles that are actually available. Add more server profiles to show more countries; device location cannot create VPN endpoints.',
                                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                  color: secondaryText,
                                  height: 1.4,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

"""
    contents = _replace_between(
        contents,
        "class VpnTab extends ConsumerWidget {",
        "class _SettingCard extends ConsumerWidget {",
        dashboard,
        vpn_tab,
        "N-VPN branded connection dashboard",
    )
    vpn_tab.write_text(contents, encoding="utf-8")

    # The existing root AppBar already uses the N-VPN SVG wordmark after
    # patch_nvpn_brand_assets; keep only the VPN surface and remove the
    # old account/Pro call-to-action from this private-server client.
    home = lantern / "lib" / "features" / "home" / "home.dart"
    home_text = home.read_text(encoding="utf-8")
    old_actions = """        actions: [
          if (isUserPro)
            AppIconButton(
              path: AppImagePaths.accountCircle,
              onPressed: () async {
                final localUser = ref.read(homeProvider).value;
                final userSignedIn = ref.read(appSettingProvider).userLoggedIn;
                await openAccountOrProAccountSetup(
                  context: context,
                  user: localUser,
                  userLoggedIn: userLoggedIn,
                );
              },
            )
          // A Pro user signs in through account setup, from the account icon.
          else if (!userLoggedIn)
            AppTextButton(
              label: 'sign_in'.i18n,
              onPressed: () => appRouter.push(const SignInEmail()),
            ),
        ],"""
    if old_actions in home_text:
        home_text = home_text.replace(old_actions, "        actions: const <Widget>[],", 1)
    elif "actions: const <Widget>[]" not in home_text:
        raise PrepareError(f"Cannot remove legacy account action from {home}")
    home.write_text(home_text, encoding="utf-8")



def patch_nvpn_free_provider_plans(lantern: Path) -> None:
    """Add free-provider shortcuts and import standard WireGuard .conf profiles."""
    core = lantern / "lantern-core" / "core.go"
    contents = core.read_text(encoding="utf-8")
    field = "serverImporter serverURLImporter\n"
    if field not in contents:
        raise PrepareError(f"Cannot add N-VPN JSON importer field: {core}")
    if "serverJSONImporter serverJSONImporter" not in contents:
        contents = contents.replace(field, field + "\tserverJSONImporter serverJSONImporter\n", 1)

    assignment = "lc.serverImporter = client\n"
    if assignment not in contents:
        raise PrepareError(f"Cannot wire N-VPN JSON importer: {core}")
    if "lc.serverJSONImporter = client" not in contents:
        contents = contents.replace(assignment, assignment + "\tlc.serverJSONImporter = client\n", 1)

    importer_interface = """type serverURLImporter interface {
	AddServersByURL(context.Context, []string, bool) ([]string, error)
}
"""
    json_interface = importer_interface + """
type serverJSONImporter interface {
	AddServersByJSON(context.Context, string) ([]string, error)
}
"""
    if importer_interface in contents:
        contents = contents.replace(importer_interface, json_interface, 1)
    elif "type serverJSONImporter interface" not in contents:
        raise PrepareError(f"Cannot add N-VPN JSON importer interface: {core}")

    detect_marker = '\turls = strings.ReplaceAll(urls, "\\r\\n", "\\n")\n'
    detect_code = """	if strings.Contains(strings.ToLower(urls), "[interface]") {
		if lc.serverJSONImporter == nil {
			return nil, fmt.Errorf("this N-VPN build cannot import WireGuard profiles")
		}
		config, err := buildNVpnWireGuardConfig(urls)
		if err != nil {
			return nil, err
		}
		tags, err := lc.serverJSONImporter.AddServersByJSON(lc.ctx, config)
		if err != nil {
			return nil, fmt.Errorf("failed to import WireGuard profile: %w", err)
		}
		return json.Marshal(tags)
	}

"""
    if detect_code.strip() not in contents:
        if detect_marker not in contents:
            raise PrepareError(f"Cannot add WireGuard config detection to {core}")
        contents = contents.replace(detect_marker, detect_code + detect_marker, 1)
    core.write_text(contents, encoding="utf-8")

    helper = lantern / "lantern-core" / "nvpn_wireguard_import.go"
    helper.write_text(r'''package lanterncore

import (
	"bufio"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net"
	"net/netip"
	"strconv"
	"strings"
)

type nvpnWireGuardPeer struct {
	Address                     string   `json:"address"`
	Port                        uint16   `json:"port"`
	PublicKey                   string   `json:"public_key"`
	PreSharedKey                string   `json:"pre_shared_key,omitempty"`
	AllowedIPs                  []string `json:"allowed_ips"`
	PersistentKeepaliveInterval int      `json:"persistent_keepalive_interval,omitempty"`
}

type nvpnWireGuardEndpoint struct {
	Type       string               `json:"type"`
	Tag        string               `json:"tag"`
	System     bool                 `json:"system"`
	MTU        int                  `json:"mtu,omitempty"`
	Address    []string             `json:"address"`
	PrivateKey string               `json:"private_key"`
	Peers      []nvpnWireGuardPeer  `json:"peers"`
}

func buildNVpnWireGuardConfig(raw string) (string, error) {
	interfaceValues := make(map[string]string)
	peerValues := make([]map[string]string, 0, 1)
	section := ""
	nickname := ""
	scanner := bufio.NewScanner(strings.NewReader(raw))
	scanner.Buffer(make([]byte, 4096), 1024*1024)

	for lineNo := 1; scanner.Scan(); lineNo++ {
		line := strings.TrimSpace(scanner.Text())
		if line == "" {
			continue
		}
		if strings.HasPrefix(line, "#") || strings.HasPrefix(line, ";") {
			const namePrefix = "# N-VPN-Name:"
			if strings.HasPrefix(strings.ToLower(line), strings.ToLower(namePrefix)) {
				nickname = strings.TrimSpace(line[len(namePrefix):])
			}
			continue
		}
		if strings.HasPrefix(line, "[") && strings.HasSuffix(line, "]") {
			section = strings.ToLower(strings.TrimSpace(line[1 : len(line)-1]))
			switch section {
			case "interface":
				if len(interfaceValues) > 0 {
					return "", fmt.Errorf("WireGuard config has more than one [Interface] section")
				}
			case "peer":
				peerValues = append(peerValues, make(map[string]string))
			default:
				return "", fmt.Errorf("unsupported WireGuard section %q on line %d", section, lineNo)
			}
			continue
		}
		key, value, ok := strings.Cut(line, "=")
		if !ok || section == "" {
			return "", fmt.Errorf("invalid WireGuard directive on line %d", lineNo)
		}
		key = strings.ToLower(strings.TrimSpace(key))
		value = strings.TrimSpace(value)
		var destination map[string]string
		switch section {
		case "interface":
			destination = interfaceValues
		case "peer":
			if len(peerValues) == 0 {
				return "", fmt.Errorf("WireGuard peer is missing on line %d", lineNo)
			}
			destination = peerValues[len(peerValues)-1]
		}
		if _, exists := destination[key]; exists {
			return "", fmt.Errorf("duplicate WireGuard setting %q on line %d", key, lineNo)
		}
		destination[key] = value
	}
	if err := scanner.Err(); err != nil {
		return "", fmt.Errorf("read WireGuard config: %w", err)
	}
	if len(interfaceValues) == 0 {
		return "", fmt.Errorf("WireGuard config is missing [Interface]")
	}

	privateKey := interfaceValues["privatekey"]
	if err := validateNVpnWireGuardKey("PrivateKey", privateKey); err != nil {
		return "", err
	}
	addresses := splitNVpnWireGuardList(interfaceValues["address"])
	if len(addresses) == 0 {
		return "", fmt.Errorf("WireGuard config is missing Interface Address")
	}
	for _, address := range addresses {
		if _, err := netip.ParsePrefix(address); err != nil {
			return "", fmt.Errorf("invalid WireGuard interface address %q: %w", address, err)
		}
	}

	mtu := 0
	if rawMTU := interfaceValues["mtu"]; rawMTU != "" {
		value, err := strconv.Atoi(rawMTU)
		if err != nil || value < 576 || value > 9000 {
			return "", fmt.Errorf("invalid WireGuard MTU %q", rawMTU)
		}
		mtu = value
	}

	if len(peerValues) == 0 {
		return "", fmt.Errorf("WireGuard config is missing [Peer]")
	}
	peers := make([]nvpnWireGuardPeer, 0, len(peerValues))
	hostParts := make([]string, 0, len(peerValues))
	for index, values := range peerValues {
		publicKey := values["publickey"]
		if err := validateNVpnWireGuardKey(fmt.Sprintf("Peer %d PublicKey", index+1), publicKey); err != nil {
			return "", err
		}
		endpoint := values["endpoint"]
		host, portText, err := net.SplitHostPort(endpoint)
		if err != nil || strings.TrimSpace(host) == "" {
			return "", fmt.Errorf("invalid WireGuard Peer %d Endpoint %q", index+1, endpoint)
		}
		port, err := strconv.Atoi(portText)
		if err != nil || port < 1 || port > 65535 {
			return "", fmt.Errorf("invalid WireGuard Peer %d endpoint port %q", index+1, portText)
		}
		allowedIPs := splitNVpnWireGuardList(values["allowedips"])
		if len(allowedIPs) == 0 {
			return "", fmt.Errorf("WireGuard Peer %d is missing AllowedIPs", index+1)
		}
		for _, prefix := range allowedIPs {
			if _, err := netip.ParsePrefix(prefix); err != nil {
				return "", fmt.Errorf("invalid WireGuard Peer %d AllowedIP %q: %w", index+1, prefix, err)
			}
		}
		preSharedKey := values["presharedkey"]
		if preSharedKey != "" {
			if err := validateNVpnWireGuardKey(fmt.Sprintf("Peer %d PresharedKey", index+1), preSharedKey); err != nil {
				return "", err
			}
		}
		keepalive := 0
		if rawKeepalive := values["persistentkeepalive"]; rawKeepalive != "" {
			keepalive, err = strconv.Atoi(rawKeepalive)
			if err != nil || keepalive < 0 || keepalive > 65535 {
				return "", fmt.Errorf("invalid WireGuard Peer %d PersistentKeepalive %q", index+1, rawKeepalive)
			}
		}
		peers = append(peers, nvpnWireGuardPeer{
			Address: host, Port: uint16(port), PublicKey: publicKey,
			PreSharedKey: preSharedKey, AllowedIPs: allowedIPs,
			PersistentKeepaliveInterval: keepalive,
		})
		hostParts = append(hostParts, strings.ToLower(host))
	}

	name := nickname
	if name == "" {
		name = hostParts[0]
	}
	tag := "nvpn-wg-" + nvpnWireGuardSlug(name) + "-" + nvpnWireGuardSlug(hostParts[0])
	if len(tag) > 63 {
		tag = strings.TrimRight(tag[:63], "-")
	}
	endpoint := nvpnWireGuardEndpoint{
		Type: "wireguard", Tag: tag, System: false,
		MTU: mtu, Address: addresses, PrivateKey: privateKey, Peers: peers,
	}
	encoded, err := json.Marshal(struct {
		Endpoints []nvpnWireGuardEndpoint `json:"endpoints"`
	}{Endpoints: []nvpnWireGuardEndpoint{endpoint}})
	if err != nil {
		return "", fmt.Errorf("encode WireGuard endpoint: %w", err)
	}
	return string(encoded), nil
}

func splitNVpnWireGuardList(raw string) []string {
	seen := make(map[string]struct{})
	result := make([]string, 0)
	for _, item := range strings.Split(raw, ",") {
		item = strings.TrimSpace(item)
		if item == "" {
			continue
		}
		if _, exists := seen[item]; exists {
			continue
		}
		seen[item] = struct{}{}
		result = append(result, item)
	}
	return result
}

func validateNVpnWireGuardKey(label, raw string) error {
	if raw == "" {
		return fmt.Errorf("WireGuard config is missing %s", label)
	}
	decoded, err := base64.StdEncoding.DecodeString(raw)
	if err != nil || len(decoded) != 32 {
		return fmt.Errorf("invalid WireGuard %s", label)
	}
	return nil
}

func nvpnWireGuardSlug(value string) string {
	var out strings.Builder
	lastDash := false
	for _, r := range strings.ToLower(value) {
		if (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9') {
			out.WriteRune(r)
			lastDash = false
		} else if !lastDash && out.Len() > 0 {
			out.WriteByte('-')
			lastDash = true
		}
	}
	return strings.Trim(out.String(), "-")
}
''', encoding="utf-8")

    go_test = lantern / "lantern-core" / "nvpn_wireguard_import_test.go"
    go_test.write_text(r'''package lanterncore

import (
	"context"
	"encoding/json"
	"strings"
	"testing"
)

type nvpnJSONImporterFunc func(context.Context, string) ([]string, error)

func (f nvpnJSONImporterFunc) AddServersByJSON(ctx context.Context, config string) ([]string, error) {
	return f(ctx, config)
}

func TestBuildNVpnWireGuardConfig(t *testing.T) {
	raw := "# N-VPN-Name: Proton Netherlands\n" +
		"[Interface]\n" +
		"PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\n" +
		"Address = 10.2.0.2/32, fd00::2/128\n" +
		"DNS = 10.2.0.1\n\n" +
		"[Peer]\n" +
		"PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\n" +
		"Endpoint = nl-free.example.net:51820\n" +
		"AllowedIPs = 0.0.0.0/0, ::/0\n" +
		"PersistentKeepalive = 25\n"
	config, err := buildNVpnWireGuardConfig(raw)
	if err != nil {
		t.Fatal(err)
	}
	var decoded struct {
		Endpoints []struct {
			Type       string   `json:"type"`
			Tag        string   `json:"tag"`
			System     bool     `json:"system"`
			Address    []string `json:"address"`
			PrivateKey string   `json:"private_key"`
			Peers      []struct {
				Address                     string   `json:"address"`
				Port                        uint16   `json:"port"`
				PublicKey                   string   `json:"public_key"`
				AllowedIPs                  []string `json:"allowed_ips"`
				PersistentKeepaliveInterval int      `json:"persistent_keepalive_interval"`
			} `json:"peers"`
		} `json:"endpoints"`
	}
	if err := json.Unmarshal([]byte(config), &decoded); err != nil {
		t.Fatal(err)
	}
	if len(decoded.Endpoints) != 1 {
		t.Fatalf("endpoints = %d, want 1", len(decoded.Endpoints))
	}
	endpoint := decoded.Endpoints[0]
	if endpoint.Type != "wireguard" || endpoint.System {
		t.Fatalf("unexpected endpoint type/system: %q/%v", endpoint.Type, endpoint.System)
	}
	if !strings.Contains(endpoint.Tag, "proton-netherlands") {
		t.Fatalf("tag %q does not include the supplied nickname", endpoint.Tag)
	}
	if len(endpoint.Address) != 2 || len(endpoint.Peers) != 1 {
		t.Fatalf("unexpected address/peer counts: %d/%d", len(endpoint.Address), len(endpoint.Peers))
	}
	if endpoint.Peers[0].Address != "nl-free.example.net" ||
		endpoint.Peers[0].Port != 51820 ||
		endpoint.Peers[0].PersistentKeepaliveInterval != 25 {
		t.Fatalf("peer was not mapped correctly: %+v", endpoint.Peers[0])
	}
}

func TestBuildNVpnWireGuardConfigRejectsInvalidValues(t *testing.T) {
	tests := []struct {
		name string
		raw  string
	}{
		{"missing interface", "[Peer]\nPublicKey = key\n"},
		{"missing private key", "[Interface]\nAddress = 10.0.0.2/32\n[Peer]\nPublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\nEndpoint = host:51820\nAllowedIPs = 0.0.0.0/0\n"},
		{"invalid endpoint port", "[Interface]\nPrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\nAddress = 10.0.0.2/32\n[Peer]\nPublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\nEndpoint = host:bad\nAllowedIPs = 0.0.0.0/0\n"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			if _, err := buildNVpnWireGuardConfig(test.raw); err == nil {
				t.Fatal("expected invalid config to be rejected")
			}
		})
	}
}

func TestLanternCoreImportsWireGuardConfigThroughJSONImporter(t *testing.T) {
	ctx := context.Background()
	var received string
	lc := &LanternCore{
		ctx: ctx,
		serverJSONImporter: nvpnJSONImporterFunc(func(gotCtx context.Context, config string) ([]string, error) {
			if gotCtx != ctx {
				t.Fatal("JSON importer received an unexpected context")
			}
			received = config
			return []string{"nvpn-wg-proton-netherlands-nl-free-example-net"}, nil
		}),
	}
	raw := "# N-VPN-Name: Proton Netherlands\n" +
		"[Interface]\n" +
		"PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\n" +
		"Address = 10.2.0.2/32\n" +
		"[Peer]\n" +
		"PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\n" +
		"Endpoint = nl-free.example.net:51820\n" +
		"AllowedIPs = 0.0.0.0/0, ::/0\n"
	result, err := lc.AddServersByURL(raw, false)
	if err != nil {
		t.Fatal(err)
	}
	var tags []string
	if err := json.Unmarshal(result, &tags); err != nil {
		t.Fatal(err)
	}
	if len(tags) != 1 || !strings.Contains(tags[0], "proton-netherlands") {
		t.Fatalf("unexpected added tags: %v", tags)
	}
	if !strings.Contains(received, "\"type\":\"wireguard\"") {
		t.Fatal("sing-box WireGuard endpoint JSON was not sent to Radiance")
	}
}
''', encoding="utf-8")

    join = lantern / "lib" / "features" / "private_server" / "join_private_server.dart"
    contents = join.read_text(encoding="utf-8")
    if "package:url_launcher/url_launcher.dart" not in contents:
        contents = contents.replace(
            "import 'package:material_ui/material_ui.dart';",
            "import 'package:material_ui/material_ui.dart';\nimport 'package:url_launcher/url_launcher.dart';",
            1,
        )
    old_helper = "helperText: 'Paste one compatible tunnel link per line to add multiple locations.',"
    new_helper = ("helperText: 'Paste one compatible tunnel link per line, or paste the full "
                  "WireGuard .conf text. Proton VPN Free supports WireGuard export.',")
    if old_helper in contents:
        contents = contents.replace(old_helper, new_helper, 1)
    elif new_helper not in contents:
        raise PrepareError(f"Could not update N-VPN provider import instructions: {join}")

    provider_card = """            SizedBox(height: 16),
            AppCard(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Free VPN providers', style: textTheme.titleMedium),
                  SizedBox(height: 6),
                  Text(
                    'Create your own free account with the provider. N-VPN never asks for or stores provider passwords.',
                    style: textTheme.bodySmall,
                  ),
                  SizedBox(height: 12),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(Icons.shield_rounded, color: Color(0xFF6D5CE7), size: 30),
                    title: Text('Proton VPN Free'),
                    subtitle: Text('No data cap • 10 free countries • export a WireGuard .conf from your Proton account and paste the full text above.'),
                    trailing: TextButton(
                      onPressed: () async {
                        await launchUrl(Uri.parse('https://protonvpn.com/free-vpn'), mode: LaunchMode.externalApplication);
                      },
                      child: Text('Open'),
                    ),
                  ),
                  Divider(height: 1),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(Icons.public_rounded, color: Color(0xFF2D8C68), size: 30),
                    title: Text('Windscribe Free'),
                    subtitle: Text('10 GB/month with confirmed email (2 GB without) • 10 countries • use Windscribe app; custom config export is paid-only.'),
                    trailing: TextButton(
                      onPressed: () async {
                        await launchUrl(Uri.parse('https://windscribe.com/features/use-for-free'), mode: LaunchMode.externalApplication);
                      },
                      child: Text('Open'),
                    ),
                  ),
                  Divider(height: 1),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(Icons.vpn_lock_rounded, color: Color(0xFF2878B9), size: 30),
                    title: Text('PrivadoVPN Free'),
                    subtitle: Text('10 GB full-speed data every 30 days • use PrivadoVPN app; manual config export is Premium-only.'),
                    trailing: TextButton(
                      onPressed: () async {
                        await launchUrl(Uri.parse('https://www.privadovpn.com/freevpn/'), mode: LaunchMode.externalApplication);
                      },
                      child: Text('Open'),
                    ),
                  ),
                  Divider(height: 1),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(Icons.lock_rounded, color: Color(0xFFCC8738), size: 30),
                    title: Text('hide.me Free'),
                    subtitle: Text('Unlimited data • one device • use hide.me app; static WireGuard configuration is Premium-only.'),
                    trailing: TextButton(
                      onPressed: () async {
                        await launchUrl(Uri.parse('https://hide.me/en/'), mode: LaunchMode.externalApplication);
                      },
                      child: Text('Open'),
                    ),
                  ),
                  SizedBox(height: 6),
                  Text(
                    'Only imported profiles appear in N-VPN locations. Windscribe, PrivadoVPN and hide.me free plans must be used in their own apps. The DNS line in a WireGuard .conf is not imported by this build; verify DNS settings before sensitive use.',
                    style: textTheme.bodySmall,
                  ),
                ],
              ),
            ),
"""
    marker = """            ),
          ],
        ),
      ),
    );
  }

  void showTrustDialog()"""
    if provider_card.strip() not in contents:
        if marker not in contents:
            raise PrepareError(f"Could not insert free VPN provider directory in {join}")
        contents = contents.replace(
            marker,
            """            ),
""" + provider_card + """          ],
        ),
      ),
    );
  }

  void showTrustDialog()""",
            1,
        )

    old_name = "    urls = urls.trim();\n    final uri = Uri.tryParse(urls);"
    new_name = """    urls = urls.trim();
    if (urls.contains('[Interface]') && serverName.trim().isNotEmpty) {
      urls = '# N-VPN-Name: ' + serverName.trim() + '\\n' + urls;
    }
    final uri = Uri.tryParse(urls);"""
    if old_name in contents:
        contents = contents.replace(old_name, new_name, 1)
    elif new_name not in contents:
        raise PrepareError(f"Could not attach the profile nickname to WireGuard import: {join}")
    join.write_text(contents, encoding="utf-8")



def patch_localized_branding(lantern: Path) -> None:
    """Replace Lantern product text in translated UI strings, not source keys."""
    locale_dir = lantern / "assets" / "locales"
    if not locale_dir.is_dir():
        raise PrepareError(f"Upstream localization directory is missing: {locale_dir}")
    for path in sorted(locale_dir.glob("*.po")):
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        in_msgstr = False
        updated = []
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith("msgid "):
                in_msgstr = False
            elif stripped.startswith("msgstr"):
                in_msgstr = True
            if in_msgstr:
                line = re.sub(r"(?i)\blantern\b", "N-VPN", line)
            updated.append(line)
        path.write_text("".join(updated), encoding="utf-8")


def patch_nvpn_theme(lantern: Path) -> None:
    """Apply N-VPN's navy/teal identity to both light and dark app themes."""
    colors = lantern / "lib" / "core" / "common" / "app_colors.dart"
    contents = colors.read_text(encoding="utf-8")
    palette = {
        "0xFFF0FDFF": "0xFFE8FAFC",
        "0xFFD6F6FA": "0xFFC8F3F5",
        "0xFF6AD8E7": "0xFF83E1E6",
        "0xFF00BDD6": "0xFF36CCD6",
        "0xFF009EB2": "0xFF00B4C3",
        "0xFF008394": "0xFF0093A5",
        "0xFF005F61": "0xFF067282",
        "0xFF004D57": "0xFF085664",
        "0xFF00353D": "0xFF073A4A",
        "0xFF012D2D": "0xFF062A3B",
    }
    for old, new in palette.items():
        if old in contents:
            contents = contents.replace(old, new)
        elif new not in contents:
            raise PrepareError(f"Could not apply N-VPN brand colour {old} in {colors}")
    colors.write_text(contents, encoding="utf-8")

def patch_android_lite_build(lantern: Path) -> None:
    """Switch Android to a release package containing only arm64-v8a."""
    abi_file = lantern / "android" / "abi-targets.properties"
    replace_once(abi_file, "android.abis=armeabi-v7a,arm64-v8a",
                 "android.abis=arm64-v8a", "Lite Android 64-bit ABI")
    makefile = lantern / "Makefile"
    replace_once(makefile,
        "\t$(call android_apk_for_abi,armeabi-v7a,android-arm,$(ANDROID_RELEASE_APK_ARMV7))",
        '\t@echo "N-VPN: skipping 32-bit ARM APK; arm64-v8a release only"',
        "Lite Android ARM32 package removal")


def patch_android_always_on(lantern: Path) -> None:
    """Recognize OS-managed Android Always-on starts, and mark all app starts."""
    service = lantern / "android" / "app" / "src" / "main" / "kotlin" / "org" / "getlantern" / "lantern" / "service" / "LanternVpnService.kt"
    replace_once(service,
        '        const val ACTION_TILE_START = "org.getlantern.TILE_START"\n',
        '        const val ACTION_TILE_START = "org.getlantern.TILE_START"\n'
        '        const val EXTRA_APP_REQUEST = "com.ntech.nvpn.APP_REQUEST"\n',
        "Always-on intent marker")
    replace_once(service,
        """        instance = this
        val action = intent?.action ?: return START_NOT_STICKY
        if (!MainActivity.receiverRegistered) {""",
        """        instance = this
        val action = intent?.action
        val appRequested = intent?.getBooleanExtra(EXTRA_APP_REQUEST, false) == true
        if (!appRequested) {
            // Android launches this service without the app marker when
            // Always-on VPN is enabled. Restore the saved connection profile.
            if (action == null || action == VpnService.SERVICE_INTERFACE) {
                if (!MainActivity.receiverRegistered) {
                    VpnStatusManager.registerVPNStatusReceiver()
                    MainActivity.receiverRegistered = true
                }
                AppLogger.i(TAG, "System Always-on start; restoring saved VPN profile")
                serviceScope.launch { startVPN() }
                return START_STICKY
            }
            return START_NOT_STICKY
        }
        if (action == null) return START_NOT_STICKY
        if (!MainActivity.receiverRegistered) {""",
        "Always-on system restore path")

    main = lantern / "android" / "app" / "src" / "main" / "kotlin" / "org" / "getlantern" / "lantern" / "MainActivity.kt"
    replace_once(main,
        """            val radianceIntent = Intent(this, LanternVpnService::class.java).apply {
                action = LanternVpnService.ACTION_START_RADIANCE
            }""",
        """            val radianceIntent = Intent(this, LanternVpnService::class.java).apply {
                action = LanternVpnService.ACTION_START_RADIANCE
                putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)
            }""",
        "MainActivity Radiance marker")
    replace_once(main,
        """                val intent = Intent(this@MainActivity, LanternVpnService::class.java).apply {
                    if (tag == null) {
                        action = LanternVpnService.ACTION_START_VPN
                    } else {
                        action = LanternVpnService.ACTION_CONNECT_TO_SERVER
                        putExtra("tag", tag)
                    }
                }""",
        """                val intent = Intent(this@MainActivity, LanternVpnService::class.java).apply {
                    if (tag == null) {
                        action = LanternVpnService.ACTION_START_VPN
                    } else {
                        action = LanternVpnService.ACTION_CONNECT_TO_SERVER
                        putExtra("tag", tag)
                    }
                    putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)
                }""",
        "MainActivity VPN marker")
    replace_once(main, ".setAction(LanternVpnService.ACTION_STOP_VPN)",
        ".setAction(LanternVpnService.ACTION_STOP_VPN)\n                        .putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)",
        "MainActivity stop marker")

    tile = lantern / "android" / "app" / "src" / "main" / "kotlin" / "org" / "getlantern" / "lantern" / "service" / "QuickTileService.kt"
    replace_once(tile, "                    action = LanternVpnService.ACTION_TILE_START\n",
        "                    action = LanternVpnService.ACTION_TILE_START\n"
        "                    putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)\n",
        "Quick Settings VPN marker")
    replace_once(tile, "                    this.action = action\n",
        "                    this.action = action\n"
        "                    putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)\n",
        "Quick Settings Radiance marker")
    replace_once(tile, ".setAction(ACTION_STOP_VPN)",
        ".setAction(ACTION_STOP_VPN)\n                    .putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)",
        "Quick Settings stop marker")

    notification = lantern / "android" / "app" / "src" / "main" / "kotlin" / "org" / "getlantern" / "lantern" / "notification" / "NotificationManager.kt"
    replace_once(notification, ".setAction(ACTION_STOP_VPN)",
        ".setAction(ACTION_STOP_VPN)\n            .putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)",
        "Notification stop marker")

    peer_test = lantern / "android" / "app" / "src" / "androidTest" / "kotlin" / "org" / "getlantern" / "lantern" / "PeerNetworkMonitorTest.kt"
    if peer_test.is_file():
        contents = peer_test.read_text(encoding="utf-8")
        old = ".setAction(VpnService.SERVICE_INTERFACE)"
        new = ".setAction(VpnService.SERVICE_INTERFACE)\n            .putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)"
        if old in contents:
            contents = contents.replace(old, new, 1)
        elif new not in contents:
            raise PrepareError(f"Could not mark PeerNetworkMonitor test intent: {peer_test}")
        peer_test.write_text(contents, encoding="utf-8")

    split_test = lantern / "android" / "app" / "src" / "androidTest" / "kotlin" / "org" / "getlantern" / "lantern" / "SplitTunnelCaptureTest.kt"
    if split_test.is_file():
        contents = split_test.read_text(encoding="utf-8")
        old = ".setAction(LanternVpnService.ACTION_START_RADIANCE)"
        new = ".setAction(LanternVpnService.ACTION_START_RADIANCE).putExtra(LanternVpnService.EXTRA_APP_REQUEST, true)"
        if old in contents:
            contents = contents.replace(old, new, 1)
        elif new not in contents:
            raise PrepareError(f"Could not mark SplitTunnelCapture test intent: {split_test}")
        split_test.write_text(contents, encoding="utf-8")

    manifest = lantern / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    replace_once(manifest,
        """            <intent-filter>
                <action android:name="android.net.VpnService" />
            </intent-filter>
        </service>""",
        """            <intent-filter>
                <action android:name="android.net.VpnService" />
            </intent-filter>
            <meta-data
                android:name="android.net.VpnService.SUPPORTS_ALWAYS_ON"
                android:value="true" />
        </service>""",
        "Always-on VPN manifest declaration")


def patch_lantern_box(lantern_box: Path) -> None:
    main = lantern_box / "cmd" / "main.go"
    replace_once(main, 'Use:               "lantern-box"',
                 'Use:               "nvpn-box"', "N-VPN data-plane CLI identity")

    makefile = lantern_box / "cmd" / "Makefile"
    text = makefile.read_text(encoding="utf-8")
    text = text.replace("-o lantern-box .", "-o nvpn-box .")
    text = text.replace("lantern-box", "nvpn-box")
    makefile.write_text(text, encoding="utf-8")


def patch_server_manager(lantern: Path, manager: Path) -> None:
    # Private-server share URLs must open the N-VPN client, not Lantern.
    server = manager / "cmd" / "server.go"
    replace_once(server, 'Scheme: "lantern", Host: "private-server"',
                 'Scheme: "nvpn", Host: "private-server"', "N-VPN private-server invite scheme")

    init_cmd = manager / "cmd" / "cmd_init.go"
    replace_once(init_cmd, "Paste this link into Lantern VPN app:",
                 "Paste this link into N-VPN app:", "private-server setup instruction")
    replace_once(init_cmd, "Or scan this QR code in Lantern VPN app:",
                 "Or scan this QR code in N-VPN app:", "private-server QR instruction")

    serve_cmd = manager / "cmd" / "cmd_serve.go"
    replace_once(serve_cmd, "Welcome to Lantern Server Manager.",
                 "Welcome to N-VPN Private Server Manager.", "private-server welcome text")

    singbox = manager / "common" / "singbox.go"
    text = singbox.read_text(encoding="utf-8")
    pairs = [
        ('const SingBoxExe = "lantern-box"', 'const SingBoxExe = "nvpn-box"'),
        ('"/etc/lantern-box"', '"/etc/nvpn-box"'),
        ('"sing-box-extensions.service"', '"nvpn-box.service"'),
    ]
    for old, new in pairs:
        if old in text:
            text = text.replace(old, new)
        elif new not in text:
            raise PrepareError(f"Could not replace server runtime marker in {singbox}: {old}")
    singbox.write_text(text, encoding="utf-8")

    service = manager / "cloud" / "lantern-server-manager.service"
    text = service.read_text(encoding="utf-8")
    text = text.replace("Description=Lantern Server Manager", "Description=N-VPN Private Server Manager")
    text = text.replace("Documentation=https://github.com/getlantern/lantern-server-manager", f"Documentation={REPOSITORY_URL}/blob/main/docs/PRIVATE_SERVER_MANAGER.md")
    text = text.replace("/usr/bin/lantern-server-manager serve -d /opt/lantern/data",
                        "/usr/local/bin/nvpn-server-manager -d /var/lib/nvpn-server --api-port 443 --vpn-port 51820 serve")
    if "Environment=NO_FIREWALLD=1" not in text:
        text = text.replace("[Service]\n", "[Service]\nEnvironment=NO_FIREWALLD=1\n", 1)
    service.write_text(text, encoding="utf-8")

    # Keep the full module namespace for source compatibility, but remove
    # Lantern-specific names from the generated private-server link path.
    readme = manager / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = text.replace("Lantern Server Manager", "N-VPN Private Server Manager")
    text = text.replace("Paste this link into Lantern VPN app", "Paste this link into N-VPN app")
    readme.write_text(text, encoding="utf-8")


def patch_private_server_share_link(lantern: Path) -> None:
    path = lantern / "lib" / "core" / "common" / "common.dart"
    old = """  final uri = Uri(
    scheme: 'https',
    host: Uri.parse(
      AppUrls.lanternOfficial,
    ).host, // ensures host is parsed correctly
    path: '/private-server',
    queryParameters: {"""
    new = """  final uri = Uri(
    scheme: AppBuildInfo.appAuthScheme,
    host: 'private-server',
    queryParameters: {"""
    replace_once(path, old, new, "N-VPN private-server share URL")


def patch_apple_and_linux_deep_links(lantern: Path) -> None:
    macos = lantern / "macos" / "Runner" / "Info.plist"
    replace_once(macos, "<string>org.getlantern.lantern</string>",
                 "<string>com.ntech.nvpn</string>", "macOS URL scheme name")
    replace_once(macos, "<string>lantern</string>",
                 "<string>nvpn</string>", "macOS URL scheme")
    replace_once(macos, "https://update.getlantern.org/update/lantern/appcast.xml?channel=stable",
                 "https://updates.nvpn.invalid/update/nvpn/appcast.xml?channel=stable",
                 "macOS update feed")

    ios = lantern / "ios" / "Runner" / "Info.plist"
    replace_once(ios, "<key>CFBundleDisplayName</key>\n\t<string>Lantern</string>",
                 "<key>CFBundleDisplayName</key>\n\t<string>N-VPN</string>", "iOS display name")
    replace_once(ios, "<key>CFBundleName</key>\n\t<string>lantern</string>",
                 "<key>CFBundleName</key>\n\t<string>nvpn</string>", "iOS bundle name")
    replace_once(ios, "<string>org.getlantern.lantern</string>",
                 "<string>com.ntech.nvpn</string>", "iOS URL scheme name")
    replace_once(ios, "<key>CFBundleURLSchemes</key>\n\t\t\t<array>\n\t\t\t\t<string>lantern</string>",
                 "<key>CFBundleURLSchemes</key>\n\t\t\t<array>\n\t\t\t\t<string>nvpn</string>", "iOS URL scheme")

    desktop_dir = lantern / "linux" / "packaging" / "desktop"
    # patch_native_installers renames lantern.desktop to nvpn.desktop before
    # this pass; support both the original and already-rebranded path so the
    # build order remains deterministic and idempotent.
    desktop = desktop_dir / "nvpn.desktop"
    if not desktop.is_file():
        desktop = desktop_dir / "lantern.desktop"
    if not desktop.is_file():
        raise PrepareError(f"Linux desktop launcher is missing in {desktop_dir}")
    text = desktop.read_text(encoding="utf-8")
    text = text.replace("Name=Lantern", "Name=N-VPN")
    text = text.replace("Exec=lantern %U", "Exec=nvpn %U")
    text = text.replace("Icon=lantern", "Icon=nvpn")
    text = text.replace("MimeType=x-scheme-handler/lantern;", "MimeType=x-scheme-handler/nvpn;")
    desktop.write_text(text, encoding="utf-8")


def patch_radiance_daemon(radiance: Path) -> None:
    # The daemon is part of the VPN runtime. Its service identities and paths
    # must be isolated from an existing Lantern installation on the same PC.
    windows = radiance / "cmd" / "lanternd" / "lanternd_windows.go"
    replace_once(windows, 'serviceName = "LanternSvc"',
                 'serviceName = "NVpnSvc"', "Windows VPN service identity")
    replace_once(windows, 'binPath     = "C:\\\\Program Files\\\\Lantern\\\\" + serviceName + ".exe"',
                 'binPath     = "C:\\\\Program Files\\\\N-VPN\\\\" + serviceName + ".exe"',
                 "Windows VPN service install path")

    # Tauri can install under a user-selected per-machine directory. Accept
    # its explicit service path while preserving the legacy default.
    windows_text = windows.read_text(encoding="utf-8")
    windows_text = re.sub(r"^\s*binPath\s*=.*\n", "", windows_text, count=1, flags=re.MULTILINE)
    if "var binPath = func() string {" not in windows_text:
        helper = r'''var binPath = func() string {
    if override := os.Getenv("NVPN_SERVICE_BIN"); override != "" {
        return override
    }
    return "C:\\Program Files\\N-VPN\\" + serviceName + ".exe"
}()

'''
        marker = "var isWindowsService bool"
        if marker in windows_text:
            windows_text = windows_text.replace(marker, helper + marker, 1)
        else:
            windows_text = windows_text.rstrip() + "\n\n" + helper
    windows.write_text(windows_text, encoding="utf-8")
    replace_once(windows, 'Description:  "Lantern Daemon Service"',
                 'Description:  "N-VPN Background VPN Service"', "Windows service description")

    linux = radiance / "cmd" / "lanternd" / "lanternd_linux.go"
    replace_once(linux, 'serviceName     = "lanternd"',
                 'serviceName     = "nvpnd"', "Linux VPN service identity")
    replace_once(linux, 'Description=Lantern VPN Daemon',
                 'Description=N-VPN Background VPN Service', "Linux service description")
    for old, new in [
        ("RuntimeDirectory=lantern", "RuntimeDirectory=nvpn"),
        ("StateDirectory=lantern", "StateDirectory=nvpn"),
        ("CacheDirectory=lantern", "CacheDirectory=nvpn"),
        ("LogsDirectory=lantern", "LogsDirectory=nvpn"),
    ]:
        replace_once(linux, old, new, "Linux service storage directory")

    darwin = radiance / "cmd" / "lanternd" / "lanternd_darwin.go"
    replace_once(darwin, 'serviceName = "com.lantern.lanternd"',
                 'serviceName = "com.ntech.nvpn.nvpnd"', "macOS launchd service identity")

    main = radiance / "cmd" / "lanternd" / "lanternd.go"
    for old, new in [
        ('return "lanternd — Lantern VPN daemon"', 'return "nvpnd — N-VPN VPN daemon"'),
        ('"lanternd: dropping daemon output', '"nvpnd: dropping daemon output'),
        ('const droppedLineNotice = "lanternd: dropped', 'const droppedLineNotice = "nvpnd: dropped'),
        ('slog.Info("Starting lanternd"', 'slog.Info("Starting nvpnd"'),
    ]:
        if old in main.read_text(encoding="utf-8"):
            text = main.read_text(encoding="utf-8").replace(old, new, 1)
            main.write_text(text, encoding="utf-8")

def patch_nvpn_brand_assets(root: Path, lantern: Path) -> None:
    source = root / "assets" / "nvpn.svg"
    if not source.is_file():
        raise PrepareError(f"N-VPN source mark is missing: {source}")
    assets = lantern / "assets" / "images"
    assets.mkdir(parents=True, exist_ok=True)
    mark = source.read_text(encoding="utf-8")
    mark_path = assets / "nvpn_mark.svg"
    mark_path.write_text(mark, encoding="utf-8")
    inner = re.sub(r"^\s*<svg[^>]*>", "", mark, count=1, flags=re.DOTALL)
    inner = re.sub(r"</svg>\s*$", "", inner, count=1, flags=re.DOTALL)
    wordmark = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="96" viewBox="0 0 360 96">'
        '<g transform="translate(0 0) scale(0.09375)">' + inner + '</g>'
        '<text x="112" y="65" fill="#0F766E" font-family="Inter,Arial,sans-serif" '
        'font-size="58" font-weight="750" letter-spacing="-1.5">N-VPN</text></svg>'
    )
    (assets / "nvpn_wordmark.svg").write_text(wordmark, encoding="utf-8")

    image_paths = lantern / "lib" / "core" / "common" / "app_image_paths.dart"
    text = image_paths.read_text(encoding="utf-8")
    text = text.replace("assets/images/lantern_logo.svg", "assets/images/nvpn_wordmark.svg")
    text = text.replace("assets/images/lantern_logo_round.svg", "assets/images/nvpn_mark.svg")
    text = text.replace("assets/images/lantern_pro.svg", "assets/images/nvpn_wordmark.svg")
    text = text.replace("assets/images/lantern_app_icon.png", "assets/images/nvpn_app_icon.png")
    text = text.replace("assets/images/app_icon.svg", "assets/images/nvpn_mark.svg")
    text = text.replace("assets/images/lantern_connected.ico", "assets/images/nvpn_connected.ico")
    text = text.replace("assets/images/lantern_connected.png", "assets/images/nvpn_connected.png")
    text = text.replace("assets/images/lantern_disconnected.ico", "assets/images/nvpn_disconnected.ico")
    text = text.replace("assets/images/lantern_disconnected.png", "assets/images/nvpn_disconnected.png")
    text = text.replace("assets/images/tray_dark_disconnected.png", "assets/images/tray_nvpn_disconnected.png")
    text = text.replace("assets/images/tray_dark_connected.png", "assets/images/tray_nvpn_connected.png")
    text = text.replace("assets/images/lantern_alert.ico", "assets/images/nvpn_alert.ico")
    text = text.replace("assets/images/lantern_alert.png", "assets/images/nvpn_alert.png")
    text = text.replace("assets/images/tray_dark_alert.png", "assets/images/tray_nvpn_alert.png")
    image_paths.write_text(text, encoding="utf-8")

    icon_svg = assets / "app_icon.svg"
    icon_svg.write_text(mark, encoding="utf-8")
    logo_widget = lantern / "lib" / "core" / "widgets" / "lantern_logo.dart"
    text = logo_widget.read_text(encoding="utf-8").replace("105.64 / 20", "360.0 / 96.0")
    logo_widget.write_text(text, encoding="utf-8")

def patch_native_installers(lantern: Path) -> None:
    # Flutter's generated native executable is still named Lantern unless
    # these CMake identities are changed as well as the installer metadata.
    linux_cmake = lantern / "linux" / "CMakeLists.txt"
    replace_once(linux_cmake, 'set(BINARY_NAME "lantern")', 'set(BINARY_NAME "nvpn")',
                 "Linux app executable name")
    replace_once(linux_cmake, 'set(APPLICATION_ID "org.getlantern.lantern")',
                 'set(APPLICATION_ID "com.ntech.nvpn")', "Linux application ID")
    windows_cmake = lantern / "windows" / "CMakeLists.txt"
    replace_once(windows_cmake, 'project(lantern LANGUAGES CXX)',
                 'project(nvpn LANGUAGES CXX)', "Windows CMake project identity")
    replace_once(windows_cmake, 'set(BINARY_NAME "lantern")', 'set(BINARY_NAME "nvpn")',
                 "Windows app executable name")

    makefile = lantern / "Makefile"
    replace_once(makefile, "LANTERND := lanternd", "LANTERND := nvpnd",
                 "native VPN daemon executable name")

    windows = lantern / "windows" / "packaging" / "exe" / "make_config.yaml"
    for old, new in [
        ("executable_name: lantern.exe", "executable_name: nvpn.exe"),
        ("output_base_file_name: lantern.exe", "output_base_file_name: nvpn.exe"),
    ]:
        replace_once(windows, old, new, "Windows installer executable name")

    inno = lantern / "windows" / "packaging" / "exe" / "inno_setup.iss"
    for old, new in [
        ('#define SvcName          "LanternSvc"', '#define SvcName          "NVpnSvc"'),
        ('#define ProgramDataDir   "{commonappdata}\\Lantern"', '#define ProgramDataDir   "{commonappdata}\\N-VPN"'),
        ('#define ServiceInstallDir "C:\\Program Files\\Lantern"', '#define ServiceInstallDir "C:\\Program Files\\N-VPN"'),
        ('SetupMutex=Global\\LanternSetup-{{APP_ID}}', 'SetupMutex=Global\\NvpnSetup-{{APP_ID}}'),
        ("{app}\\arm64\\lanternd.exe", "{app}\\arm64\\nvpnd.exe"),
        ("{app}\\lanternd.exe", "{app}\\nvpnd.exe"),
    ]:
        replace_once(inno, old, new, "Windows installer service identity/path")
    if "[Registry]" not in inno.read_text(encoding="utf-8"):
        text = inno.read_text(encoding="utf-8")
        insert = r'''[Registry]
; Register N-VPN private-server invite links (nvpn://private-server?...).
Root: HKCU; Subkey: "Software\Classes\nvpn"; ValueType: string; ValueName: ""; ValueData: "URL:N-VPN Private Server"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\nvpn"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\nvpn\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{{EXECUTABLE_NAME}}"",0"
Root: HKCU; Subkey: "Software\Classes\nvpn\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{{EXECUTABLE_NAME}}"" ""%1"""

'''
        text = text.replace("[Icons]\n", insert + "[Icons]\n", 1)
        inno.write_text(text, encoding="utf-8")

    deb = lantern / "linux" / "packaging" / "deb" / "make_config.yaml"
    text = deb.read_text(encoding="utf-8")
    for old, new in [
        ("display_name: Lantern", "display_name: N-VPN"),
        ("display_name: N-VPN", "display_name: N-VPN"),
        ("package_name: Lantern", "package_name: nvpn-lite"),
        ("package_name: N-VPN", "package_name: nvpn-lite"),
        ("name: teamlantern", "name: N Tech"),
        ("email: admin@getlantern.org", "email: support@nvpn.invalid"),
        ("  - Lantern", "  - N-VPN"),
        ("generic_name: Lantern", "generic_name: VPN"),
    ]:
        text = text.replace(old, new)
    deb.write_text(text, encoding="utf-8")

    nfpm = lantern / "linux" / "packaging" / "nfpm.yaml"
    text = nfpm.read_text(encoding="utf-8")
    for old, new in [
        ("name: lantern", "name: nvpn-lite"),
        ("name: nvpn", "name: nvpn-lite"),
        ("maintainer: teamlantern <admin@getlantern.org>", "maintainer: N Tech"),
        ("description: Lantern", "description: N-VPN"),
        ("description: N-VPN", "description: N-VPN"),
        ("vendor: teamlantern", "vendor: N Tech"),
        ("homepage: https://getlantern.org", f"homepage: {REPOSITORY_URL}"),
        ("license: Other", "license: GPL-3.0"),
        ("/usr/lib/lantern", "/usr/lib/nvpn"),
        ("dst: /usr/bin/lantern", "dst: /usr/bin/nvpn"),
        ("src: /usr/lib/nvpn/lantern", "src: /usr/lib/nvpn/nvpn"),
        ("linux/packaging/desktop/lantern.desktop", "linux/packaging/desktop/nvpn.desktop"),
        ("assets/images/lantern_app_icon.png", "assets/images/nvpn_mark.svg"),
        ("/apps/lantern.png", "/apps/nvpn.svg"),
        ("/usr/share/icons/hicolor/128x128/apps/nvpn.svg", "/usr/share/icons/hicolor/scalable/apps/nvpn.svg"),
    ]:
        text = text.replace(old, new)
    nfpm.write_text(text, encoding="utf-8")

    postinst = lantern / "linux" / "packaging" / "deb" / "scripts" / "postinst"
    text = postinst.read_text(encoding="utf-8")
    text = text.replace("lantern postinst", "nvpn postinst")
    text = text.replace("/usr/lib/lantern/lanternd install", "/usr/lib/nvpn/nvpnd install")
    postinst.write_text(text, encoding="utf-8")

    prerm = lantern / "linux" / "packaging" / "deb" / "scripts" / "prerm"
    text = prerm.read_text(encoding="utf-8")
    text = text.replace("/usr/lib/lantern/lanternd uninstall", "/usr/lib/nvpn/nvpnd uninstall")
    prerm.write_text(text, encoding="utf-8")

    postrm = lantern / "linux" / "packaging" / "deb" / "scripts" / "postrm"
    text = postrm.read_text(encoding="utf-8").replace("lanternd.service", "nvpnd.service")
    postrm.write_text(text, encoding="utf-8")

    desktop = lantern / "linux" / "packaging" / "desktop" / "lantern.desktop"
    nvpn_desktop = desktop.with_name("nvpn.desktop")
    if not nvpn_desktop.exists():
        desktop.rename(nvpn_desktop)
    if "Name=Lantern" in nvpn_desktop.read_text(encoding="utf-8"):
        replace_once(nvpn_desktop, "Name=Lantern", "Name=N-VPN", "Linux app display name")
    elif "Name=N-VPN" not in nvpn_desktop.read_text(encoding="utf-8"):
        raise PrepareError(f"Unexpected Linux desktop display name: {nvpn_desktop}")
    replace_once(nvpn_desktop, "Exec=lantern %U", "Exec=nvpn %U", "Linux launcher command")
    text = nvpn_desktop.read_text(encoding="utf-8")
    text = text.replace("Icon=lantern", "Icon=nvpn")
    text = text.replace("x-scheme-handler/lantern", "x-scheme-handler/nvpn")
    nvpn_desktop.write_text(text, encoding="utf-8")

def patch_apple_bundle_ids(lantern: Path) -> None:
    xcode_files = [
        lantern / "macos" / "Runner.xcodeproj" / "project.pbxproj",
        lantern / "ios" / "Runner.xcodeproj" / "project.pbxproj",
    ]
    for path in xcode_files:
        text = path.read_text(encoding="utf-8")
        text = text.replace("org.getlantern.lantern", "com.ntech.nvpn")
        if path.parts[-3] == "macos":
            text = text.replace("Lantern.app", "N-VPN.app")
            text = text.replace('INFOPLIST_KEY_CFBundleDisplayName = "Lantern Network Extension";',
                                'INFOPLIST_KEY_CFBundleDisplayName = "N-VPN Network Extension";')
            text = text.replace("INFOPLIST_KEY_CFBundleDisplayName = Lantern;",
                                'INFOPLIST_KEY_CFBundleDisplayName = "N-VPN";')
            text = text.replace("DEVELOPMENT_TEAM[sdk=macosx*] = ACZRKC3LQ9;",
                                'DEVELOPMENT_TEAM[sdk=macosx*] = "";')
            text = text.replace('CODE_SIGN_IDENTITY = "Developer ID Application: Brave New Software Project, Inc (ACZRKC3LQ9)";',
                                'CODE_SIGN_IDENTITY = "";')
            text = text.replace('PROVISIONING_PROFILE_SPECIFIER[sdk=macosx*] = "MacOS Tunnel Development Profile";',
                                'PROVISIONING_PROFILE_SPECIFIER[sdk=macosx*] = "";')
            text = text.replace('PROVISIONING_PROFILE_SPECIFIER[sdk=macosx*] = "Macos Development Profile";',
                                'PROVISIONING_PROFILE_SPECIFIER[sdk=macosx*] = "";')
            text = text.replace('TEST_HOST = "$(BUILT_PRODUCTS_DIR)/N-VPN.app/$(BUNDLE_EXECUTABLE_FOLDER_PATH)/Lantern";',
                                'TEST_HOST = "$(BUILT_PRODUCTS_DIR)/N-VPN.app/$(BUNDLE_EXECUTABLE_FOLDER_PATH)/N-VPN";')
            # Keep the Flutter target name Runner, but use N-VPN as its product executable.
            target_old = '''name = Runner;
			productName = Runner;
			productReference = 33CC10ED2044A3C60003C045 /* N-VPN.app */;'''
            target_new = '''name = Runner;
			productName = "N-VPN";
			productReference = 33CC10ED2044A3C60003C045 /* N-VPN.app */;'''
            if target_old in text:
                text = text.replace(target_old, target_new, 1)
        # Remove any remaining Lantern-owned team identifiers from Xcode project
        # metadata. The user's own signing team is supplied only for a signed build.
        text = text.replace("ACZRKC3LQ9", "")
        path.write_text(text, encoding="utf-8")

    makefile = lantern / "Makefile"
    text = makefile.read_text(encoding="utf-8")
    text = text.replace("org.getlantern.lantern.PacketTunnel.systemextension",
                        "com.ntech.nvpn.PacketTunnel.systemextension")
    makefile.write_text(text, encoding="utf-8")

    entitlement_files = [
        lantern / "macos" / "PacketTunnel" / "PacketTunnel.entitlements",
        lantern / "macos" / "PacketTunnel" / "PacketTunnelDebug.entitlements",
        lantern / "macos" / "PacketTunnel" / "PacketTunnelRelease.entitlements",
        lantern / "macos" / "Runner" / "Release.entitlements",
        lantern / "ios" / "Runner" / "Runner.entitlements",
        lantern / "ios" / "Tunnel" / "Tunnel.entitlements",
        lantern / "ios" / "LanternWidget" / "LanternWidget.entitlements",
    ]
    for path in entitlement_files:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        text = text.replace("group.getlantern.lantern", "group.com.ntech.nvpn")
        # Remove upstream team and associated domains. The app's own Apple
        # developer account must supply the signing team at build time.
        text = re.sub(
            r"\s*<key>com.apple.developer.team-identifier</key>\s*<string>.*?</string>",
            "", text, flags=re.DOTALL,
        )
        text = re.sub(
            r"\s*<key>com.apple.developer.application-identifier</key>\s*<string>.*?</string>",
            "", text, flags=re.DOTALL,
        )
        text = re.sub(
            r"\s*<key>com.apple.developer.associated-domains</key>\s*<array>.*?</array>",
            "", text, flags=re.DOTALL,
        )
        path.write_text(text, encoding="utf-8")


def prepare(root: Path, check_only: bool = False) -> None:
    lantern = root / "third_party" / "lantern"
    radiance = root / "third_party" / "radiance"
    manager = root / "third_party" / "lantern-server-manager"
    lantern_box = root / "third_party" / "lantern-box"
    require_pin(lantern, LANTERN_COMMIT, "Lantern")
    require_pin(radiance, RADIANCE_COMMIT, "Radiance")
    require_pin(manager, SERVER_MANAGER_COMMIT, "Lantern Server Manager")
    require_pin(lantern_box, LANTERN_BOX_COMMIT, "Lantern Box")
    if check_only:
        return

    patch_go_module(lantern)
    patch_server_manager_go_module(manager)
    patch_lantern_box(lantern_box)
    patch_radiance_endpoints(radiance)
    patch_radiance_daemon(radiance)
    patch_app_urls(lantern)
    patch_android_identity(lantern)
    patch_desktop_branding(lantern)
    patch_lite_features(lantern)
    patch_nvpn_lite_ui(lantern)
    patch_nvpn_dashboard_ui(lantern)
    patch_nvpn_multi_profile_import(lantern)
    patch_nvpn_free_provider_plans(lantern)
    patch_localized_branding(lantern)
    patch_nvpn_theme(lantern)
    patch_android_lite_build(lantern)
    patch_android_always_on(lantern)
    patch_nvpn_brand_assets(root, lantern)
    patch_native_installers(lantern)
    patch_apple_bundle_ids(lantern)
    patch_server_manager(lantern, manager)
    patch_private_server_share_link(lantern)
    patch_apple_and_linux_deep_links(lantern)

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

    # lantern-box is declared GPL-3.0 by its GitHub repository metadata,
    # but that pinned tree omits a license file. Carry the unmodified canonical
    # GPL text from the same upstream Lantern project into the build workspace.
    if not (lantern_box / "LICENSE").is_file():
        shutil.copyfile(lantern / "LICENSE", lantern_box / "LICENSE")

    # Preserve upstream license/copyright files exactly; branding is applied
    # only to product-facing metadata and service endpoints.
    for source in (lantern, radiance, manager, lantern_box):
        if not (source / "LICENSE").is_file():
            raise PrepareError(f"Upstream license file is missing: {source / 'LICENSE'}")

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
    print("N-VPN Lantern/Radiance source pins verified.")
    if not args.check_only:
        print("N-VPN branding, free-first client features, arm64 release and Always-on VPN applied.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
