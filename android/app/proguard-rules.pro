# Retain WireGuard classes referenced by the library manifest/service bridge.
-keep class com.wireguard.android.backend.GoBackend$VpnService { *; }
-keep class com.wireguard.android.backend.GoBackend { *; }
-keep class com.wireguard.config.** { *; }
-keep class com.wireguard.crypto.** { *; }
