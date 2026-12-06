package com.ntech.nvpn;

import android.app.Application;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import com.wireguard.android.backend.GoBackend;
import com.wireguard.android.backend.Tunnel;
import com.wireguard.config.Config;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Shares one GoBackend and Tunnel instance between the Activity and the
 * Android Always-on VPN callback. Android can start the VPN service after
 * reboot without opening MainActivity first.
 */
public final class NvpnApplication extends Application {
    private static final String TAG = "N-VPN";

    public interface TunnelStateListener {
        void onTunnelStateChanged(Tunnel.State state);
    }

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private volatile TunnelStateListener listener;

    private GoBackend backend;
    private final Tunnel tunnel = new Tunnel() {
        @Override
        public String getName() {
            return "N-VPN";
        }

        @Override
        public void onStateChange(State newState) {
            TunnelStateListener current = listener;
            if (current != null) {
                mainHandler.post(() -> {
                    TunnelStateListener latest = listener;
                    if (latest != null) latest.onTunnelStateChanged(newState);
                });
            }
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        backend = new GoBackend(getApplicationContext());

        // GoBackend invokes this when Android starts its VPN service for
        // Always-on VPN. The encrypted config is restored without launching UI.
        GoBackend.setAlwaysOnCallback(this::restoreAlwaysOnTunnel);
    }

    private void restoreAlwaysOnTunnel() {
        executor.execute(() -> {
            try {
                String payload = SecureConfigStore.load(getApplicationContext());
                if (payload == null || payload.isEmpty()) {
                    Log.e(TAG, "Always-on was requested but no encrypted profile is stored.");
                    return;
                }

                JSONObject saved = new JSONObject(payload);
                String configText = saved.optString("config", "");
                if (configText.isEmpty()) {
                    Log.e(TAG, "Always-on was requested but the saved WireGuard profile is empty.");
                    return;
                }

                Config config = Config.parse(new ByteArrayInputStream(
                        configText.getBytes(StandardCharsets.UTF_8)));
                backend.setState(tunnel, Tunnel.State.UP, config);
                Log.i(TAG, "N-VPN restored by Android Always-on VPN.");
            } catch (Exception error) {
                // Android lockdown remains owned by the system. A failed
                // restore must never be treated as a protected connection.
                Log.e(TAG, "Could not restore the Always-on WireGuard tunnel.", error);
            }
        });
    }

    public GoBackend getBackend() {
        return backend;
    }

    public Tunnel getTunnel() {
        return tunnel;
    }

    public ExecutorService getExecutor() {
        return executor;
    }

    public void setTunnelStateListener(TunnelStateListener value) {
        listener = value;
    }
}
