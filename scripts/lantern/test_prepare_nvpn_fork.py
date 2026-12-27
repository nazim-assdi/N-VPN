import tempfile
import unittest
from pathlib import Path

from prepare_nvpn_fork import (
    patch_android_identity,
    patch_app_urls,
    patch_apple_and_linux_deep_links,
    patch_apple_bundle_ids,
    patch_desktop_branding,
    patch_go_module,
    patch_native_installers,
    patch_nvpn_brand_assets,
    patch_localized_branding,
    patch_radiance_daemon,
    patch_radiance_endpoints,
    patch_server_manager,
    patch_server_manager_go_module,
    patch_lite_features,
    patch_android_lite_build,
    patch_android_always_on,
    patch_nvpn_lite_ui,
    patch_nvpn_dashboard_ui,
    patch_nvpn_free_provider_plans,
    patch_nvpn_multi_profile_import,
    patch_nvpn_theme,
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

    def test_radiance_uses_private_server_mode_and_bounded_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = root / "backend"
            backend.mkdir()
            (backend / "radiance.go").write_text(
                "settings.ConfigFetchDisabledKey: env.GetBool(env.DisableFetch),\n",
                encoding="utf-8",
            )
            servers = root / "servers"
            servers.mkdir()
            (servers / "manager.go").write_text(
                "client.RetryMax = 10\n"
                "\tclient.RetryWaitMin = 1 * time.Second\n"
                "\tclient.RetryWaitMax = 10 * time.Second\n",
                encoding="utf-8",
            )
            patch_radiance_endpoints(root)
            backend_text = (backend / "radiance.go").read_text(encoding="utf-8")
            manager_text = (servers / "manager.go").read_text(encoding="utf-8")
            self.assertIn("settings.ConfigFetchDisabledKey: true,", backend_text)
            self.assertNotIn("env.GetBool(env.DisableFetch)", backend_text)
            self.assertIn("client.RetryMax = 3", manager_text)
            self.assertIn("500 * time.Millisecond", manager_text)
            self.assertIn("3 * time.Second", manager_text)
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
            linux_dir = root / "linux"
            linux_dir.mkdir(parents=True)
            (linux_dir / "CMakeLists.txt").write_text(
                'set(BINARY_NAME "lantern")\nset(APPLICATION_ID "org.getlantern.lantern")\n',
                encoding="utf-8",
            )
            (root / "windows" / "CMakeLists.txt").parent.mkdir(parents=True)
            (root / "windows" / "CMakeLists.txt").write_text(
                'project(lantern LANGUAGES CXX)\nset(BINARY_NAME "lantern")\n',
                encoding="utf-8",
            )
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
            self.assertIn("package_name: nvpn-lite", (deb / "make_config.yaml").read_text(encoding="utf-8"))
            self.assertIn("name: nvpn", (root / "linux" / "packaging" / "nfpm.yaml").read_text(encoding="utf-8"))
            self.assertIn("Name=N-VPN", (desktop / "lantern.desktop").read_text(encoding="utf-8"))


    def test_nvpn_brand_assets_are_vector_and_app_logo_paths_are_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "assets").mkdir(parents=True)
            (root / "assets" / "nvpn.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">'
                '<rect width="100" height="100" fill="#0B1220"/>'
                '<path d="M50 8 L82 25 L50 90 L18 25 Z" fill="#10B981"/></svg>',
                encoding="utf-8",
            )
            lantern = root / "third_party" / "lantern"
            images = lantern / "assets" / "images"
            images.mkdir(parents=True)
            common = lantern / "lib" / "core" / "common"
            common.mkdir(parents=True)
            widgets = lantern / "lib" / "core" / "widgets"
            widgets.mkdir(parents=True)
            (common / "app_image_paths.dart").write_text(
                "static const lanternLogo = 'assets/images/lantern_logo.svg';\\n"
                "static const lanternLogoRounded = 'assets/images/lantern_logo_round.svg';\\n"
                "static const lanternPro = 'assets/images/lantern_pro.svg';\\n"
                "static const appIcon = 'assets/images/lantern_app_icon.png';\\n"
                "static const appIconSVG = 'assets/images/app_icon.svg';\\n",
                encoding="utf-8",
            )
            (widgets / "lantern_logo.dart").write_text(
                "final aspectRatio = 105.64 / 20;", encoding="utf-8"
            )
            patch_nvpn_brand_assets(root, lantern)
            self.assertTrue((images / "nvpn_mark.svg").is_file())
            self.assertTrue((images / "nvpn_wordmark.svg").is_file())
            self.assertIn("N-VPN", (images / "nvpn_wordmark.svg").read_text(encoding="utf-8"))
            paths = (common / "app_image_paths.dart").read_text(encoding="utf-8")
            self.assertIn("assets/images/nvpn_wordmark.svg", paths)
            self.assertIn("assets/images/nvpn_mark.svg", paths)
            self.assertIn("360.0 / 96.0", (widgets / "lantern_logo.dart").read_text(encoding="utf-8"))

    def test_localized_ui_brand_uses_nvpn_without_changing_translation_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            locale_dir = Path(tmp) / "assets" / "locales"
            locale_dir.mkdir(parents=True)
            english = locale_dir / "en.po"
            english.write_text(
                'msgid "brand_key"\n'
                'msgstr "Welcome to Lantern!"\n\n'
                'msgid "continued_key"\n'
                'msgstr ""\n'
                '"Lantern is now connected."\n\n'
                'msgid "lantern_servers"\n'
                'msgstr "Lantern Servers"\n',
                encoding="utf-8",
            )
            patch_localized_branding(Path(tmp))
            updated = english.read_text(encoding="utf-8")
            self.assertIn('msgid "lantern_servers"', updated)
            self.assertIn('msgstr "N-VPN Servers"', updated)
            self.assertIn('msgstr "Welcome to N-VPN!"', updated)
            self.assertIn('"N-VPN is now connected."', updated)
            self.assertNotIn('msgstr "Lantern Servers"', updated)


    def test_radiance_daemon_uses_distinct_nvpn_service_identities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            daemon = root / "cmd" / "lanternd"
            daemon.mkdir(parents=True)
            (daemon / "lanternd_windows.go").write_text(
                'serviceName = "LanternSvc"\\n'
                + 'binPath     = "C:\\\\Program Files\\\\Lantern\\\\" + serviceName + ".exe"\\n'
                + 'Description:  "Lantern Daemon Service"\\n',
                encoding="utf-8",
            )
            (daemon / "lanternd_linux.go").write_text(
                'serviceName     = "lanternd"\\n'
                'systemdUnitPath = "/usr/lib/systemd/system/" + serviceName + ".service"\\n'
                'Description=Lantern VPN Daemon\\n'
                'RuntimeDirectory=lantern\\nStateDirectory=lantern\\n'
                'CacheDirectory=lantern\\nLogsDirectory=lantern\\n',
                encoding="utf-8",
            )
            (daemon / "lanternd_darwin.go").write_text(
                'serviceName = "com.lantern.lanternd"\\n', encoding="utf-8"
            )
            (daemon / "lanternd.go").write_text(
                'func (daemonArgs) Description() string { return "lanternd — Lantern VPN daemon" }\\n'
                'slog.Info("Starting lanternd")\\n',
                encoding="utf-8",
            )
            patch_radiance_daemon(root)
            win = (daemon / "lanternd_windows.go").read_text(encoding="utf-8")
            linux = (daemon / "lanternd_linux.go").read_text(encoding="utf-8")
            darwin = (daemon / "lanternd_darwin.go").read_text(encoding="utf-8")
            main = (daemon / "lanternd.go").read_text(encoding="utf-8")
            self.assertIn('serviceName = "NVpnSvc"', win)
            self.assertIn('C:\\\\Program Files\\\\N-VPN\\\\', win)
            self.assertIn("N-VPN Background VPN Service", win)
            self.assertIn("NVPN_SERVICE_BIN", win)
            self.assertIn('serviceName     = "nvpnd"', linux)
            self.assertIn("RuntimeDirectory=nvpn", linux)
            self.assertIn('serviceName = "com.ntech.nvpn.nvpnd"', darwin)
            self.assertIn("nvpnd — N-VPN VPN daemon", main)

    def test_native_installers_register_nvpn_scheme_and_service_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Makefile").write_text("LANTERND := lanternd\n", encoding="utf-8")
            linux_dir = root / "linux"
            linux_dir.mkdir(parents=True)
            (linux_dir / "CMakeLists.txt").write_text(
                'set(BINARY_NAME "lantern")\nset(APPLICATION_ID "org.getlantern.lantern")\n',
                encoding="utf-8",
            )
            windows_cmake = root / "windows"
            windows_cmake.mkdir(parents=True)
            (windows_cmake / "CMakeLists.txt").write_text(
                'project(lantern LANGUAGES CXX)\nset(BINARY_NAME "lantern")\n',
                encoding="utf-8",
            )
            windows = root / "windows" / "packaging" / "exe"
            windows.mkdir(parents=True)
            (windows / "make_config.yaml").write_text(
                "executable_name: lantern.exe\noutput_base_file_name: lantern.exe\n",
                encoding="utf-8",
            )
            inno = windows / "inno_setup.iss"
            inno.write_text(r'''#define SvcName          "LanternSvc"
#define ProgramDataDir   "{commonappdata}\Lantern"
#define ServiceInstallDir "C:\Program Files\Lantern"
SetupMutex=Global\LanternSetup-{{APP_ID}}
{app}\arm64\lanternd.exe
{app}\lanternd.exe
[Icons]
''', encoding="utf-8")
            deb_dir = root / "linux" / "packaging" / "deb"
            scripts = deb_dir / "scripts"
            scripts.mkdir(parents=True)
            (deb_dir / "make_config.yaml").write_text(
                "display_name: Lantern\npackage_name: Lantern\n"
                "maintainer:\n  name: teamlantern\n  email: admin@getlantern.org\n"
                "keywords:\n  - Lantern\ngeneric_name: Lantern\n",
                encoding="utf-8",
            )
            (scripts / "postinst").write_text(
                'warn "lantern postinst: install daemon"\\n'
                '/usr/lib/lantern/lanternd install --log-level=info\\n',
                encoding="utf-8",
            )
            (scripts / "prerm").write_text(
                '/usr/lib/lantern/lanternd uninstall\\n', encoding="utf-8"
            )
            (scripts / "postrm").write_text(
                'systemctl reset-failed lanternd.service\\n', encoding="utf-8"
            )
            packaging = root / "linux" / "packaging"
            (packaging / "nfpm.yaml").write_text(
                "name: lantern\nmaintainer: teamlantern <admin@getlantern.org>\n"
                "description: Lantern\nvendor: teamlantern\n"
                "homepage: https://getlantern.org\nlicense: Other\n"
                "src: /usr/lib/lantern/lantern\ndst: /usr/bin/lantern\n"
                "src: linux/packaging/desktop/lantern.desktop\n"
                "src: assets/images/lantern_app_icon.png\n"
                "dst: /usr/share/icons/hicolor/128x128/apps/lantern.png\n",
                encoding="utf-8",
            )
            desktop_dir = packaging / "desktop"
            desktop_dir.mkdir(parents=True)
            (desktop_dir / "lantern.desktop").write_text(
                "Name=Lantern\nExec=lantern %U\nIcon=lantern\n"
                "MimeType=x-scheme-handler/lantern;\n",
                encoding="utf-8",
            )
            patch_native_installers(root)
            self.assertIn("LANTERND := nvpnd", (root / "Makefile").read_text(encoding="utf-8"))
            self.assertIn('set(BINARY_NAME "nvpn")', (root / "linux" / "CMakeLists.txt").read_text(encoding="utf-8"))
            self.assertIn('set(BINARY_NAME "nvpn")', (root / "windows" / "CMakeLists.txt").read_text(encoding="utf-8"))
            self.assertIn("executable_name: nvpn.exe", (windows / "make_config.yaml").read_text(encoding="utf-8"))
            inno_content = inno.read_text(encoding="utf-8")
            self.assertIn('SvcName          "NVpnSvc"', inno_content)
            self.assertIn(r"Program Files\N-VPN", inno_content)
            self.assertIn("[Registry]", inno_content)
            self.assertIn(r"Software\Classes\nvpn", inno_content)
            self.assertIn(r'ValueData: """{app}\{{EXECUTABLE_NAME}}"",0"', inno_content)
            self.assertIn(r'ValueData: """{app}\{{EXECUTABLE_NAME}}"" ""%1"""', inno_content)
            self.assertTrue((desktop_dir / "nvpn.desktop").is_file())
            self.assertIn("Exec=nvpn %U", (desktop_dir / "nvpn.desktop").read_text(encoding="utf-8"))
            deb_content = (deb_dir / "make_config.yaml").read_text(encoding="utf-8")
            self.assertIn("package_name: nvpn-lite", deb_content)
            postinst = (scripts / "postinst").read_text(encoding="utf-8")
            prerm = (scripts / "prerm").read_text(encoding="utf-8")
            postrm = (scripts / "postrm").read_text(encoding="utf-8")
            self.assertIn("/usr/lib/nvpn/nvpnd install", postinst)
            self.assertIn("/usr/lib/nvpn/nvpnd uninstall", prerm)
            self.assertIn("nvpnd.service", postrm)
            nfpm_content = (packaging / "nfpm.yaml").read_text(encoding="utf-8")
            self.assertIn("name: nvpn-lite", nfpm_content)
            self.assertIn("/usr/bin/nvpn", nfpm_content)
            self.assertIn("assets/images/nvpn_mark.svg", nfpm_content)
            self.assertIn("/usr/share/icons/hicolor/scalable/apps/nvpn.svg", nfpm_content)

    def test_apple_bundle_ids_and_entitlements_do_not_use_lantern_team_or_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Makefile").write_text(
                "SYSTEM_EXTENSION_DIR = org.getlantern.lantern.PacketTunnel.systemextension\\n",
                encoding="utf-8",
            )
            paths = [
                "macos/Runner.xcodeproj/project.pbxproj",
                "ios/Runner.xcodeproj/project.pbxproj",
            ]
            for path in paths:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("org.getlantern.lantern.PacketTunnel\n", encoding="utf-8")
            entitlements = [
                "macos/PacketTunnel/PacketTunnel.entitlements",
                "macos/PacketTunnel/PacketTunnelDebug.entitlements",
                "macos/PacketTunnel/PacketTunnelRelease.entitlements",
                "macos/Runner/Release.entitlements",
                "ios/Runner/Runner.entitlements",
                "ios/Tunnel/Tunnel.entitlements",
                "ios/LanternWidget/LanternWidget.entitlements",
            ]
            for path in entitlements:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("""<key>com.apple.developer.team-identifier</key><string>ACZRKC3LQ9</string>
<key>com.apple.developer.application-identifier</key><string>ACZRKC3LQ9.org.getlantern.lantern</string>
<key>com.apple.developer.associated-domains</key><array><string>applinks:lantern.io</string></array>
<key>com.apple.security.application-groups</key><array><string>group.getlantern.lantern</string></array>""", encoding="utf-8")
            patch_apple_bundle_ids(root)
            self.assertIn("com.ntech.nvpn.PacketTunnel", (root / paths[0]).read_text(encoding="utf-8"))
            for path in entitlements:
                result = (root / path).read_text(encoding="utf-8")
                self.assertIn("group.com.ntech.nvpn", result)
                self.assertNotIn("lantern.io", result)
                self.assertNotIn("ACZRKC3LQ9", result)
                self.assertNotIn("org.getlantern", result)

    def test_private_server_manager_generates_nvpn_invites_and_uses_nvpn_box_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "manager"
            (manager / "cmd").mkdir(parents=True)
            (manager / "common").mkdir()
            (manager / "cloud").mkdir()
            (manager / "cmd" / "server.go").write_text(
                'url.URL{Scheme: "lantern", Host: "private-server", RawQuery: q.Encode()}\n',
                encoding="utf-8",
            )
            (manager / "cmd" / "cmd_init.go").write_text(
                "Paste this link into Lantern VPN app:\n"
                "Or scan this QR code in Lantern VPN app:\n",
                encoding="utf-8",
            )
            (manager / "cmd" / "cmd_serve.go").write_text(
                "Welcome to Lantern Server Manager.", encoding="utf-8"
            )
            (manager / "common" / "singbox.go").write_text(
                'const SingBoxExe = "lantern-box"\n'
                'os.MkdirAll("/etc/lantern-box", 0755)\n'
                'exec.Command("systemctl", "restart", "sing-box-extensions.service")\n',
                encoding="utf-8",
            )
            (manager / "cloud" / "lantern-server-manager.service").write_text(
                "[Unit]\nDescription=Lantern Server Manager\n"
                "Documentation=https://github.com/getlantern/lantern-server-manager\n"
                "[Service]\n"
                "ExecStart=/usr/bin/lantern-server-manager serve -d /opt/lantern/data\n",
                encoding="utf-8",
            )
            (manager / "README.md").write_text(
                "Lantern Server Manager\nPaste this link into Lantern VPN app", encoding="utf-8"
            )
            patch_server_manager(root / "client", manager)
            self.assertIn('Scheme: "nvpn"', (manager / "cmd" / "server.go").read_text(encoding="utf-8"))
            init_text = (manager / "cmd" / "cmd_init.go").read_text(encoding="utf-8")
            self.assertIn("Paste this link into N-VPN app", init_text)
            self.assertIn("Or scan this QR code in N-VPN app", init_text)
            singbox = (manager / "common" / "singbox.go").read_text(encoding="utf-8")
            self.assertIn('SingBoxExe = "nvpn-box"', singbox)
            self.assertIn("/etc/nvpn-box", singbox)
            self.assertIn("nvpn-box.service", singbox)
            service = (manager / "cloud" / "lantern-server-manager.service").read_text(encoding="utf-8")
            self.assertIn("nvpn-server-manager", service)
            self.assertIn("NO_FIREWALLD=1", service)

    def test_linux_deep_link_overlay_accepts_renamed_nvpn_desktop_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            macos = root / "macos" / "Runner"
            macos.mkdir(parents=True)
            (macos / "Info.plist").write_text(
                "<string>org.getlantern.lantern</string>\n"
                "<string>lantern</string>\n"
                "https://update.getlantern.org/update/lantern/appcast.xml?channel=stable\n",
                encoding="utf-8",
            )
            ios = root / "ios" / "Runner"
            ios.mkdir(parents=True)
            (ios / "Info.plist").write_text(
                "<key>CFBundleDisplayName</key>\n\t<string>Lantern</string>\n"
                "<key>CFBundleName</key>\n\t<string>lantern</string>\n"
                "<string>org.getlantern.lantern</string>\n"
                "<key>CFBundleURLSchemes</key>\n\t\t\t<array>\n\t\t\t\t<string>lantern</string>\n",
                encoding="utf-8",
            )
            desktop = root / "linux" / "packaging" / "desktop"
            desktop.mkdir(parents=True)
            (desktop / "nvpn.desktop").write_text(
                "Name=N-VPN\nExec=nvpn %U\nIcon=nvpn\n"
                "MimeType=x-scheme-handler/nvpn;\n",
                encoding="utf-8",
            )
            patch_apple_and_linux_deep_links(root)
            result = (desktop / "nvpn.desktop").read_text(encoding="utf-8")
            self.assertIn("Exec=nvpn %U", result)
            self.assertIn("MimeType=x-scheme-handler/nvpn;", result)
            self.assertFalse((desktop / "lantern.desktop").exists())

    def test_manager_module_uses_local_lantern_box_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "go.mod").write_text(
                "module github.com/getlantern/lantern-server-manager\\n"
                "// replace github.com/getlantern/lantern-box => ../lantern-box\\n",
                encoding="utf-8",
            )
            patch_server_manager_go_module(root)
            self.assertIn(
                "replace github.com/getlantern/lantern-box => ../lantern-box",
                (root / "go.mod").read_text(encoding="utf-8"),
            )



    def test_android_lite_build_is_arm64_release_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "android").mkdir()
            (root / "android" / "abi-targets.properties").write_text(
                "android.abis=armeabi-v7a,arm64-v8a\n", encoding="utf-8"
            )
            (root / "Makefile").write_text(
                "android-apk-release:\n"
                "\t$(call android_apk_for_abi,arm64-v8a,android-arm64,$(ANDROID_RELEASE_APK))\n"
                "\t$(call android_apk_for_abi,armeabi-v7a,android-arm,$(ANDROID_RELEASE_APK_ARMV7))\n",
                encoding="utf-8",
            )
            patch_android_lite_build(root)
            abi = (root / "android" / "abi-targets.properties").read_text(encoding="utf-8")
            makefile = (root / "Makefile").read_text(encoding="utf-8")
            self.assertIn("android.abis=arm64-v8a", abi)
            self.assertNotIn("armeabi-v7a", abi)
            self.assertIn("skipping 32-bit ARM APK", makefile)
            self.assertNotIn("ANDROID_RELEASE_APK_ARMV7", makefile)

    def test_android_system_always_on_restores_saved_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "android" / "app" / "src" / "main"
            service_dir = base / "kotlin" / "org" / "getlantern" / "lantern" / "service"
            service_dir.mkdir(parents=True)
            service = service_dir / "LanternVpnService.kt"
            service.write_text(
                '        const val ACTION_TILE_START = "org.getlantern.TILE_START"\n'
                "override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {\n"
                "        instance = this\n"
                "        val action = intent?.action ?: return START_NOT_STICKY\n"
                "        if (!MainActivity.receiverRegistered) {\n"
                "            VpnStatusManager.registerVPNStatusReceiver()\n"
                "        }\n",
                encoding="utf-8",
            )
            main_dir = base / "kotlin" / "org" / "getlantern" / "lantern"
            main_dir.mkdir(parents=True, exist_ok=True)
            (main_dir / "MainActivity.kt").write_text(
                "            val radianceIntent = Intent(this, LanternVpnService::class.java).apply {\n"
                "                action = LanternVpnService.ACTION_START_RADIANCE\n"
                "            }\n"
                "                val intent = Intent(this@MainActivity, LanternVpnService::class.java).apply {\n"
                "                    if (tag == null) {\n"
                "                        action = LanternVpnService.ACTION_START_VPN\n"
                "                    } else {\n"
                "                        action = LanternVpnService.ACTION_CONNECT_TO_SERVER\n"
                "                        putExtra(\"tag\", tag)\n"
                "                    }\n"
                "                }\n"
                ".setAction(LanternVpnService.ACTION_STOP_VPN)\n",
                encoding="utf-8",
            )
            (service_dir / "QuickTileService.kt").write_text(
                "                    action = LanternVpnService.ACTION_TILE_START\n"
                "                    this.action = action\n"
                ".setAction(ACTION_STOP_VPN)\n",
                encoding="utf-8",
            )
            notification_dir = base / "kotlin" / "org" / "getlantern" / "lantern" / "notification"
            notification_dir.mkdir(parents=True)
            (notification_dir / "NotificationManager.kt").write_text(
                ".setAction(ACTION_STOP_VPN)\n", encoding="utf-8"
            )
            (base / "AndroidManifest.xml").write_text(
                '            <intent-filter>\n'
                '                <action android:name="android.net.VpnService" />\n'
                '            </intent-filter>\n'
                '        </service>\n',
                encoding="utf-8",
            )
            patch_android_always_on(root)
            service_text = service.read_text(encoding="utf-8")
            self.assertIn("EXTRA_APP_REQUEST", service_text)
            self.assertIn("System Always-on start; restoring saved VPN profile", service_text)
            self.assertIn("serviceScope.launch { startVPN() }", service_text)
            self.assertIn("return START_STICKY", service_text)
            self.assertIn(
                "android.net.VpnService.SUPPORTS_ALWAYS_ON",
                (base / "AndroidManifest.xml").read_text(encoding="utf-8"),
            )
            self.assertIn("EXTRA_APP_REQUEST", (main_dir / "MainActivity.kt").read_text(encoding="utf-8"))
            self.assertIn("EXTRA_APP_REQUEST", (service_dir / "QuickTileService.kt").read_text(encoding="utf-8"))
            self.assertIn("EXTRA_APP_REQUEST", (notification_dir / "NotificationManager.kt").read_text(encoding="utf-8"))

    def test_lite_disables_billing_and_enables_client_feature_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = root / "lib" / "core" / "common"
            common.mkdir(parents=True)
            (common / "app_build_info.dart").write_text(
                "static const bool enablePayments = !suppressIdentifyingFeatures;\n"
                "static const bool enableHelperInvites = !suppressIdentifyingFeatures;\n",
                encoding="utf-8",
            )
            ref_dir = root / "lib" / "core" / "extensions"
            ref_dir.mkdir(parents=True)
            (ref_dir / "ref.dart").write_text(
                "final isUserProProvider = Provider<bool>((ref) {\n"
                "  return ref.watch(\n"
                "    homeProvider.select((value) => value.value?.legacyUserData.isPro ?? false),\n"
                "  );\n"
                "});\n"
                "final canSelectServerProvider = Provider<bool>((ref) {\n"
                "  if (ref.watch(isUserProProvider)) return true;\n"
                "  final dataCap = ref.watch(dataCapInfoProvider);\n"
                "  // AsyncValue.value keeps the previous result while refetching or after an\n"
                "  // error, which may predate a Pro-to-free downgrade.\n"
                "  if (dataCap.isLoading || dataCap.hasError) return false;\n"
                "  return dataCap.value?.enabled == false;\n"
                "});\n"
                "final isUserExpiredProvider = Provider<bool>((ref) {\n"
                "  return ref.watch(\n"
                "    homeProvider.select(\n"
                "      (value) => value.value?.legacyUserData.isExpired ?? false,\n"
                "    ),\n"
                "  );\n"
                "});\n"
                "final proRenewalProvider = Provider<ProRenewalInfo>((ref) {\n"
                "  final user = ref.watch(homeProvider);\n"
                "  if (user == null) return ProRenewalInfo.none;\n"
                "  return ProRenewalInfo.none;\n"
                "});\n",
                encoding="utf-8",
            )
            home = root / "lib" / "features" / "home" / "provider"
            home.mkdir(parents=True)
            (home / "home_notifier.dart").write_text(
                "    if (!isPro) {\n"
                "      unawaited(_resetServerLocationIfDataCapped());\n"
                "    }\n",
                encoding="utf-8",
            )
            feature_flags = root / "lib" / "features" / "home" / "provider" / "feature_flag_notifier.dart"
            feature_flags.parent.mkdir(parents=True, exist_ok=True)
            feature_flags.write_text(
                "  @override\n"
                "  Map<String, dynamic> build() {\n"
                "    fetchFeatureFlags();\n"
                "    return {};\n"
                "  }\n",
                encoding="utf-8",
            )
            services = root / "lib" / "core" / "services"
            services.mkdir(parents=True)
            (services / "injection_container.dart").write_text(
                "  if (PlatformUtils.isIOS) {\n"
                "    // StoreKit can deliver pending transaction updates at launch;\n"
                "    appPurchase.init();\n"
                "  }\n",
                encoding="utf-8",
            )
            plans = root / "lib" / "features" / "plans" / "provider"
            plans.mkdir(parents=True)
            (plans / "plans_notifier.dart").write_text(
                "import 'package:lantern/core/common/common.dart';\n"
                "Future<bool> _loadStoreProducts() async {\n"
                "    if (!isStoreVersion()) {\n"
                "      return true;\n"
                "    }\n"
                "    return true;\n"
                "}\n",
                encoding="utf-8",
            )
            setting = root / "lib" / "features" / "setting"
            setting.mkdir(parents=True)
            (setting / "setting.dart").write_text(
                "import 'package:lantern/core/common/common.dart';\n"
                "if (userLoggedIn || isUserPro) {}\n"
                "if (isUserPro || isExpired) {}\n"
                "if (!isStoreVersion()) ...[\n"
                "if (canUseStoreBilling() && !isUserPro) ...[\n",
                encoding="utf-8",
            )
            account = root / "lib" / "features" / "account"
            account.mkdir(parents=True)
            (account / "account.dart").write_text(
                "import 'package:lantern/core/common/common.dart';\n"
                "final isExpired = ref.watch(isUserExpiredProvider);\n"
                "final isPro = ref.watch(isUserProProvider);\n"
                "if (isUserFree) {}\n",
                encoding="utf-8",
            )
            patch_lite_features(root)
            build_info_text = (common / "app_build_info.dart").read_text(encoding="utf-8")
            self.assertIn("enablePayments = false", build_info_text)
            self.assertIn("enableHelperInvites = false", build_info_text)
            providers = (ref_dir / "ref.dart").read_text(encoding="utf-8")
            self.assertIn("isUserProProvider = Provider<bool>((ref) => false)", providers)
            self.assertIn("canSelectServerProvider = Provider<bool>((ref) => true)", providers)
            self.assertIn("ProRenewalInfo.none", providers)
            self.assertNotIn("dataCapInfoProvider", providers)
            self.assertNotIn("_resetServerLocationIfDataCapped());", (home / "home_notifier.dart").read_text(encoding="utf-8"))
            self.assertIn("PlatformUtils.isIOS && AppBuildInfo.enablePayments", (services / "injection_container.dart").read_text(encoding="utf-8"))
            self.assertIn("!AppBuildInfo.enablePayments || !isStoreVersion()", (plans / "plans_notifier.dart").read_text(encoding="utf-8"))
            self.assertIn("if (isAuthenticated)", (setting / "setting.dart").read_text(encoding="utf-8"))
            self.assertIn(
                "Map<String, dynamic> build() => const <String, dynamic>{};",
                feature_flags.read_text(encoding="utf-8"),
            )
            setting_text = (setting / "setting.dart").read_text(encoding="utf-8")
            self.assertIn("AppBuildInfo.enablePayments && (isUserPro || isExpired)", setting_text)
            self.assertIn("AppBuildInfo.enablePayments && !isStoreVersion()", setting_text)
            self.assertIn("AppBuildInfo.enablePayments && canUseStoreBilling()", setting_text)
            account_text = (account / "account.dart").read_text(encoding="utf-8")
            self.assertIn("AppBuildInfo.enablePayments && ref.watch", account_text)
            self.assertIn("AppBuildInfo.enablePayments && isUserFree", account_text)




    def test_nvpn_dashboard_replaces_legacy_tab_with_real_profile_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "lantern"
            home = root / "lib" / "features" / "home"
            vpn_tab = home / "vpn_tab.dart"
            vpn_tab.parent.mkdir(parents=True)
            vpn_tab.write_text(
                "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';\n"
                "import '../../core/common/common.dart';\n"
                "class VpnTab extends ConsumerWidget {}\n"
                "class _SettingCard extends ConsumerWidget {}\n",
                encoding="utf-8",
            )

            patch_nvpn_dashboard_ui(root)

            dashboard = vpn_tab.read_text(encoding="utf-8")
            self.assertIn("N-VPN", dashboard)
            self.assertIn("Connected", dashboard)
            self.assertIn("VPNStatus.connected", dashboard)
            self.assertIn("VPNSwitch().onVPNStateChange", dashboard)
            self.assertIn("Connect", dashboard)
            self.assertIn("Disconnect", dashboard)
            self.assertIn("ServerSelection()", dashboard)
            self.assertIn("JoinPrivateServer()", dashboard)
            self.assertIn("availableServersProvider", dashboard)
            self.assertIn("saved location profiles", dashboard)
            self.assertNotIn("ProBanner", dashboard)
            self.assertNotIn("ActionMode", dashboard)
            self.assertNotIn("Your locations", dashboard)
            self.assertNotIn("Personal Proxies", dashboard)

            # Running the overlay twice writes the same compact screen.
            first = dashboard
            patch_nvpn_dashboard_ui(root)
            self.assertEqual(first, vpn_tab.read_text(encoding="utf-8"))
    def test_nvpn_private_server_ui_and_theme_are_applied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lantern = root / "lantern"
            vpn = lantern / "lib" / "features" / "vpn"
            home_dir = lantern / "lib" / "features" / "home"
            provider_dir = vpn / "provider"
            common_dir = lantern / "lib" / "core" / "common"
            provider_dir.mkdir(parents=True)
            home_dir.mkdir(parents=True)
            common_dir.mkdir(parents=True)

            (home_dir / "vpn_tab.dart").write_text(
                "import 'package:lantern/features/vpn/provider/server_location_notifier.dart';\n"
                "if (!tvShell && ref.watch(personalProxyWaitingProvider)) {}\n"
                "else if (proBannerShows(ref)) {}\n"
                "if (!isUserPro) ...{\n"
                "final showDataUsage = smallScreen &&\n"
                "        !isUserPro &&\n"
                "        serverType != ServerLocationType.privateServer;\n",
                encoding="utf-8",
            )
            (vpn / "server_selection.dart").write_text(
                "  Widget _buildBody(\n"
                "    AvailableServers servers,\n"
                "    ServerLocation selected,\n"
                "    bool isUserPro,\n"
                "  ) {\n"
                "    return const SizedBox();\n"
                "  }\n"
                "  Widget _buildTabs(AvailableServers servers, bool isUserPro) {\n"
                "    return const SizedBox();\n"
                "  }\n"
                "        AppTile(\n"
                "          tileKey: const Key('server_selection.setup_private_server'),\n"
                "          label: 'setup_private_server'.i18n,\n"
                "          onPressed: () => context.pushRoute(PrivateServerSetup()),\n"
                "        ),\n"
                "        const DividerSpace(padding: EdgeInsets.zero),\n"
                "    final invites =\n"
                "        ref.watch(helperInvitesAvailableProvider) &&\n"
                "        !PlatformUtils.isTv;\n"
                "    final hasPersonalProxies = ref.watch(\n"
                "      helpersProvider.select((s) => s.view.helpers.isNotEmpty),\n"
                "    );\n"
                "    final selectedFriend = selected.personalProxyFriendTag;\n"
                "        PersonalProxiesSection(\n"
                "          selectedFriend: selectedFriend,\n"
                "          onSelectFriend: (h) => _select(\n"
                "            ServerLocationType.personalProxy,\n"
                "            personalProxySelection(h.outboundTag),\n"
                "            ServerLocation.personalProxy(friendTag: h.outboundTag),\n"
                "          ),\n"
                "        ),\n"
                "label: 'setup_private_server'.i18n,\n"
                "            onPressed: () => context.pushRoute(VPNSetting()),\n",
                encoding="utf-8",
            )
            (provider_dir / "available_servers_notifier.dart").write_text(
                "  Future<void> refreshAvailableServersAfterProbeSettle() async {\n"
                "    await forceFetchAvailableServers();\n"
                "    await Future.delayed(const Duration(seconds: 4));\n"
                "  }\n"
                "  /// A config that drops the personal proxies group refreshes this list;\n",
                encoding="utf-8",
            )
            (home_dir / "home.dart").write_text(
                "    // Congratulate the user once per converted referral\n"
                "    ref.read(homeProvider);\n"
                "    final tabController = useTabController(initialLength: 2);\n"
                "    final shareActive = ref.watch(shareProvider.select((s) => s.active));\n"
                "    ref.read(shareSnapshotPollingProvider);\n"
                "    final userLoggedIn = ref.watch(appSettingProvider);\n"
                "        actions: [\n"
                "          if (isUserPro)\n"
                "            AppIconButton(\n"
                "              path: AppImagePaths.accountCircle,\n"
                "              onPressed: () async {\n"
                "                final localUser = ref.read(homeProvider).value;\n"
                "                final userSignedIn = ref.read(appSettingProvider).userLoggedIn;\n"
                "                await openAccountOrProAccountSetup(\n"
                "                  context: context,\n"
                "                  user: localUser,\n"
                "                  userLoggedIn: userSignedIn,\n"
                "                );\n"
                "              },\n"
                "            )\n"
                "          // A Pro user signs in through account setup, from the account icon.\n"
                "          else if (!userLoggedIn)\n"
                "            AppTextButton(\n"
                "              label: 'sign_in'.i18n,\n"
                "              onPressed: () => appRouter.push(const SignInEmail()),\n"
                "            ),\n"
                "        ],\n"
                "    // Reconcile the share UI with the backend before anything reads its\n"
                "    ref.read(shareProvider);\n"
                "    // A device that has used helper invites refreshes them at launch\n"
                "    ref.read(helpersProvider);\n"
                "    // A friend who claimed an invite waits on approval\n"
                "    useHelperApprovalPrompt(\n"
                "      context,\n"
                "    );\n"
                "    usePersonalProxiesIntro(\n"
                "      context,\n"
                "    );\n"
                "    // A newly approved pairing this device helps:\n"
                "    ref.listen<VPNStatus>(vpnProvider);\n"
                "    return Scaffold(\n",
                encoding="utf-8",
            )
            (common_dir / "app_colors.dart").write_text(
                "blue1 = 0xFFF0FDFF;\n"
                "blue2 = 0xFFD6F6FA;\n"
                "blue3 = 0xFF6AD8E7;\n"
                "blue4 = 0xFF00BDD6;\n"
                "blue5 = 0xFF009EB2;\n"
                "blue6 = 0xFF008394;\n"
                "blue7 = 0xFF005F61;\n"
                "blue8 = 0xFF004D57;\n"
                "blue9 = 0xFF00353D;\n"
                "blue10 = 0xFF012D2D;\n",
                encoding="utf-8",
            )

            patch_nvpn_lite_ui(lantern)
            patch_nvpn_theme(lantern)

            vpn_tab = (home_dir / "vpn_tab.dart").read_text(encoding="utf-8")
            selection = (vpn / "server_selection.dart").read_text(encoding="utf-8")
            available = (provider_dir / "available_servers_notifier.dart").read_text(encoding="utf-8")
            home = (home_dir / "home.dart").read_text(encoding="utf-8")
            colors = (common_dir / "app_colors.dart").read_text(encoding="utf-8")
            self.assertIn("AppBuildInfo.enablePayments && proBannerShows(ref)", vpn_tab)
            self.assertIn("PrivateServerLocationListView()", selection)
            self.assertIn("JoinPrivateServer()", selection)
            self.assertNotIn("PrivateServerSetup()", selection)
            self.assertNotIn("PersonalProxiesSection", selection)
            self.assertIn("const invites = false;", selection)
            self.assertIn("const hasPersonalProxies = false;", selection)
            self.assertNotIn("setup_private_server", selection)
            self.assertNotIn("Future.delayed(const Duration(seconds: 4))", available)
            self.assertNotIn("shareSnapshotPollingProvider", home)
            self.assertNotIn("usePersonalProxiesIntro", home)
            self.assertEqual(
                home.count("final tabController = useTabController(initialLength: 2);"),
                1,
            )
            self.assertEqual(home.count("return Scaffold("), 1)
            self.assertIn("0xFF062A3B", colors)



    def test_free_provider_directory_and_wireguard_config_import_are_added(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "lantern"
            core_dir = root / "lantern-core"
            core_dir.mkdir(parents=True)
            (core_dir / "core.go").write_text(
                "package lanterncore\n"
                "type LanternCore struct {\n"
                "    serverImporter serverURLImporter\n"
                "}\n"
                "func initCore() {\n"
                "    lc.serverImporter = client\n"
                "}\n"
                "type serverURLImporter interface {\n"
                "\tAddServersByURL(context.Context, []string, bool) ([]string, error)\n"
                "}\n"
                "func (lc *LanternCore) AddServersByURL(urls string, _ bool) ([]byte, error) {\n"
                "\turls = strings.ReplaceAll(urls, \"\r\n\", \"\n\")\n"
                "}\n",
                encoding="utf-8",
            )
            join = root / "lib" / "features" / "private_server" / "join_private_server.dart"
            join.parent.mkdir(parents=True)
            join.write_text(
                "import 'package:material_ui/material_ui.dart';\n"
                "helperText: 'Paste one compatible tunnel link per line to add multiple locations.',\n"
                "            ),\n"
                "          ],\n"
                "        ),\n"
                "      ),\n"
                "    );\n"
                "  }\n\n"
                "  void showTrustDialog() {}\n"
                "  Future<void> onJoinServer(String urls, String serverName) async {\n"
                "    urls = urls.trim();\n"
                "    final uri = Uri.tryParse(urls);\n"
                "  }\n",
                encoding="utf-8",
            )

            patch_nvpn_free_provider_plans(root)

            core = (core_dir / "core.go").read_text(encoding="utf-8")
            self.assertIn("serverJSONImporter serverJSONImporter", core)
            self.assertIn("lc.serverJSONImporter = client", core)
            self.assertIn("buildNVpnWireGuardConfig(urls)", core)
            helper = (core_dir / "nvpn_wireguard_import.go").read_text(encoding="utf-8")
            self.assertIn('Type: "wireguard"', helper)
            self.assertIn("validateNVpnWireGuardKey", helper)
            self.assertTrue((core_dir / "nvpn_wireguard_import_test.go").is_file())

            ui = join.read_text(encoding="utf-8")
            self.assertIn("package:url_launcher/url_launcher.dart", ui)
            self.assertIn("Free VPN providers", ui)
            self.assertIn("Proton VPN Free", ui)
            self.assertIn("Windscribe Free", ui)
            self.assertIn("PrivadoVPN Free", ui)
            self.assertIn("hide.me Free", ui)
            self.assertIn("urls.contains('[Interface]')", ui)
            self.assertIn("# N-VPN-Name:", ui)

    def test_multi_profile_import_and_unlocated_nodes_remain_selectable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_dir = root / "lantern-core"
            core_dir.mkdir()
            (core_dir / "core.go").write_text(r"""func (lc *LanternCore) AddServersByURL(urls string, _ bool) ([]byte, error) {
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
}""", encoding="utf-8")

            join = root / "lib" / "features" / "private_server" / "join_private_server.dart"
            join.parent.mkdir(parents=True)
            join.write_text("""                    autocorrect: false,
                    enableIMEPersonalizedLearning: false,
                    prefixIcon: AppImage(path: AppImagePaths.key),""", encoding="utf-8")

            selection = root / "lib" / "features" / "vpn" / "server_selection.dart"
            selection.parent.mkdir(parents=True)
            selection.write_text(r"""  Widget _privateServerTile(Server server, bool isSelected) => AppTile(
    tileKey: Key('server_selection.private_server.${server.tag}'),
    onPressed: () {
      if (isSelected) {
        return;
      }
    },
    icon: Flag(
      countryCode: server.location.countryCode,
      size: const Size(40, 28),
    ),
    label: server.tag,
    subtitle: Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Text(
        '${server.location.city} - ${server.type}',
        style: _textTheme!.labelMedium!.copyWith(color: context.textTertiary),
      ),
    ),
    trailing: isSelected ? AppImage(path: AppImagePaths.blot) : null,
  );""", encoding="utf-8")

            patch_nvpn_multi_profile_import(root)
            core = (core_dir / "core.go").read_text(encoding="utf-8")
            tests = (core_dir / "nvpn_multi_profile_import_test.go").read_text(encoding="utf-8")
            field = join.read_text(encoding="utf-8")
            tile = selection.read_text(encoding="utf-8")
            self.assertIn('strings.Split(urls, "\\n")', core)
            self.assertIn("private-server invitations must be imported separately", core)
            self.assertIn("TestNVpnMultiProfileImportUsesEachNonEmptyLine", tests)
            self.assertIn("TestNVpnMultiProfileImportRejectsMixedInviteAndProfiles", tests)
            self.assertIn("maxLines: 6", field)
            self.assertIn("TextInputType.multiline", field)
            self.assertIn("one compatible tunnel link per line", field)
            self.assertIn("server.serverIP", tile)
            self.assertIn("AppImagePaths.location", tile)
            self.assertIn("locationLabel", tile)

            # The overlay may run again after a cached workspace restore.
            patch_nvpn_multi_profile_import(root)
            self.assertEqual(core, (core_dir / "core.go").read_text(encoding="utf-8"))


    def test_tauri_windows_service_hook_uses_valid_shared_data_folder_and_surfaces_errors(self):
        repo_root = Path(__file__).resolve().parents[2]
        hook = repo_root / "tauri-lite" / "src-tauri" / "windows" / "hooks.nsh"
        content = hook.read_text(encoding="utf-8")
        self.assertIn("$COMMONPROGRAMDATA", content)
        self.assertNotIn("$COMMONAPPDATA", content)
        self.assertIn('/TIMEOUT=120000', content)
        self.assertIn('StrCmp $0 "0" nvpn_service_install_ok', content)
        self.assertIn('result: $0', content)
        self.assertNotIn("\\\\", content)


if __name__ == "__main__":
    unittest.main()
