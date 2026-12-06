package com.ntech.nvpn;

import android.os.Build;

import java.io.File;

final class RootRiskDetector {
    private static final String[] SU_PATHS = {
            "/system/bin/su",
            "/system/xbin/su",
            "/sbin/su",
            "/system_ext/bin/su",
            "/vendor/bin/su",
            "/data/adb/magisk"
    };

    private RootRiskDetector() {}

    static boolean isProbablyRootedOrDebuggable() {
        if (Build.TAGS != null && Build.TAGS.contains("test-keys")) return true;
        if (android.os.Debug.isDebuggerConnected() || android.os.Debug.waitingForDebugger()) return true;
        for (String path : SU_PATHS) {
            if (new File(path).exists()) return true;
        }
        return false;
    }
}
