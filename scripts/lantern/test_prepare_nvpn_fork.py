import tempfile
import unittest
from pathlib import Path

from prepare_nvpn_fork import (
    patch_android_identity,
    patch_app_urls,
    patch_desktop_branding,
    patch_go_module,
    patch_radiance_endpoints,
)

class OverlayTests(unittest.TestCase):
    def test_go_module_uses_the_pinned_local_radiance_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "go.mod").write_text(
                "module github.com/getlantern/lantern\n\n// replace github.com/getlantern/radiance => ../radiance\n",
                encoding="utf-8",
            )
            patch_go_module(root)
            content = (root / "go.mod").read_text(encoding="utf-8")
            self.assertIn("\nreplace github.com/getlantern/radiance => ../radiance\n", content)
            patch_go_module(root)
            self.assertEqual(content, (root / "go.mod").read_text(encoding="utf-8"))

    def test_radiance_never_uses_lantern_production_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = root / "common"
            common.mkdir()
            (common / "constants.go").write_text(
                'ProServerURL      = "https://api.getiantem.org"\n'
                'StageProServerURL = "https://api.staging.iantem.io/pro-server"\n'
                'BaseURL           = "https://df.iantem.io/api/v1"\n'
                'StageBaseURL      = "https://api.staging.iantem.io/v1"\n',
                encoding="utf-8",
            )
            patch_radiance_endpoints(root)
            content = (common / "constants.go").read_text(encoding="utf-8")
            self.assertIn("https://api.nvpn.invalid/v1", content)
            self.assertIn("https://api.nvpn.invalid/pro-server", content)
            self.assertNotIn("getiantem.org", content)
            self.assertNotIn("iantem.io", content)
            patch_radiance_endpoints(root)

    def test_app_links_and_updates_point_to_nvpn_or_an_inert_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "lib" / "core" / "common"
            path.mkdir(parents=True)
            (path / "app_urls.dart").write_text(
                "https://lantern.io/forums\nhttps://support.lantern.io\n"
                "https://lantern.io\nhttps://github.com/getlantern/lantern\n"
                "https://t.me/lantern_official_bot\nhttps://unbounded.lantern.io\n"
                "https://s3.amazonaws.com/lantern.io/releases/production/latest\n"
                "lantern-installer-armv7.apk\nlantern-installer.apk\n"
                "lantern-installer.exe\nlantern-installer.dmg\n"
                "https://update.getlantern.org/update/lantern\n"
                "https://update.staging.iantem.io/update/lantern/appcast.xml?channel=beta\n"
                "https://github.com/getlantern/lantern-server-manager\n"
                "https://cloud.digitalocean.com/account/billing\n"
                "faq = '$lanternOfficial/faq'\n"
                "privacyPolicy = '$lanternOfficial/privacy'\n"
                "termsOfService = '$lanternOfficial/terms'\n"
                "downloadAndroid = '$lanternOfficial/download?os=android'\n"
                "downloadWindows = '$lanternOfficial/download?os=windows'\n"
                "downloadIos = '$lanternOfficial/download?os=ios'\n"
                "downloadMac = '$lanternOfficial/download?os=mac'\n"
                "downloadLinux = '$lanternOfficial/download?os=linux'\n",
                encoding="utf-8",
            )
            patch_app_urls(root)
            content = (path / "app_urls.dart").read_text(encoding="utf-8")
            self.assertIn("github.com/nazim-assdi/N-VPN", content)
            self.assertIn("updates.nvpn.invalid", content)
            self.assertNotIn("getlantern", content)
            self.assertNotIn("lantern.io", content)
            self.assertNotIn("iantem.io", content)

    def test_android_package_and_user_visible_identity_are_nvpn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gradle = root / "android" / "app"
            gradle.mkdir(parents=True)
            (gradle / "build.gradle").write_text(
                'packageName                 : "org.getlantern.lantern"\n'
                'appName                     : "Lantern"\n'
                'sessionName                 : "LanternVpn"\n'
                'appAuthScheme: stealthMode ? "mobileapp" : "lantern"\n',
                encoding="utf-8",
            )
            manifest = gradle / "src" / "main"
            manifest.mkdir(parents=True)
            (manifest / "AndroidManifest.xml").write_text(
                '<data android:host="lantern.io" />\n', encoding="utf-8"
            )
            dart = root / "lib" / "core" / "common"
            dart.mkdir(parents=True)
            (dart / "app_build_info.dart").write_text(
                "defaultValue: 'org.getlantern.lantern'\n"
                "defaultValue: 'Lantern'\n"
                "defaultValue: 'LanternVpn'\n"
                "defaultValue: 'lantern'\n",
                encoding="utf-8",
            )
            (root / "pubspec.yaml").write_text("name: lantern\ndescription: Lantern\n", encoding="utf-8")
            patch_android_identity(root)
            self.assertIn("com.ntech.nvpn", (gradle / "build.gradle").read_text(encoding="utf-8"))
            self.assertIn("N-VPN", (gradle / "build.gradle").read_text(encoding="utf-8"))
            self.assertIn('android:host="nvpn.invalid"', (manifest / "AndroidManifest.xml").read_text(encoding="utf-8"))
            self.assertIn("com.ntech.nvpn", (dart / "app_build_info.dart").read_text(encoding="utf-8"))
            self.assertIn("description: N-VPN", (root / "pubspec.yaml").read_text(encoding="utf-8"))

    def test_desktop_packages_use_unique_nvpn_product_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            windows = root / "windows" / "packaging" / "exe"
            windows.mkdir(parents=True)
            (windows / "make_config.yaml").write_text(
                "app_id: 5B599538-42C1-4026-A579-AF079F21A65E\n"
                "display_name: Lantern\npublisher: getlantern\n"
                "publisher_url: https://github.com/getlantern/lantern\n"
                "install_dir_name: Lantern\n",
                encoding="utf-8",
            )
            runner = root / "windows" / "runner"
            runner.mkdir(parents=True)
            (runner / "main.cpp").write_text(
                'Local\\\\org.getlantern.lantern.single-instance\n'
                'window.Create(L"lantern", origin, size)\n',
                encoding="utf-8",
            )
            (runner / "Runner.rc").write_text(
                '"org.getlantern"\n"lantern"\n"Copyright org.getlantern"\n',
                encoding="utf-8",
            )
            deb = root / "linux" / "packaging" / "deb"
            (deb / "scripts").mkdir(parents=True)
            (deb / "make_config.yaml").write_text(
                "display_name: Lantern\npackage_name: Lantern\n"
                "maintainer:\n  name: teamlantern\n  email: admin@getlantern.org\n"
                "keywords:\n  - Lantern\ngeneric_name: Lantern\n",
                encoding="utf-8",
            )
            (root / "linux" / "packaging").mkdir(parents=True, exist_ok=True)
            (root / "linux" / "packaging" / "nfpm.yaml").write_text(
                "name: lantern\nmaintainer: teamlantern <admin@getlantern.org>\n"
                "description: Lantern\nvendor: teamlantern\n"
                "homepage: https://getlantern.org\nlicense: Other\n",
                encoding="utf-8",
            )
            desktop = root / "linux" / "packaging" / "desktop"
            desktop.mkdir(parents=True)
            (desktop / "lantern.desktop").write_text(
                "Name=Lantern\nGenericName=Lantern\n"
                "Comment=Lantern Internet Freedom Tool\n"
                "Keywords=Lantern;VPN;Privacy;\n",
                encoding="utf-8",
            )
            patch_desktop_branding(root)
            win_meta = (windows / "make_config.yaml").read_text(encoding="utf-8")
            self.assertIn("display_name: N-VPN", win_meta)
            self.assertIn("publisher: N Tech", win_meta)
            self.assertNotIn("5B599538-42C1-4026-A579-AF079F21A65E", win_meta)
            self.assertIn("N-VPN", (runner / "main.cpp").read_text(encoding="utf-8"))
            self.assertIn("N Tech", (runner / "Runner.rc").read_text(encoding="utf-8"))
            self.assertIn("package_name: nvpn", (deb / "make_config.yaml").read_text(encoding="utf-8"))
            self.assertIn("name: nvpn", (root / "linux" / "packaging" / "nfpm.yaml").read_text(encoding="utf-8"))
            self.assertIn("Name=N-VPN", (desktop / "lantern.desktop").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
