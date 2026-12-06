package com.ntech.nvpn;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.net.VpnService;
import android.os.Bundle;
import android.provider.Settings;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import com.wireguard.android.backend.GoBackend;
import com.wireguard.android.backend.Tunnel;
import com.wireguard.config.Config;
import com.wireguard.crypto.KeyPair;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int REQUEST_VPN_PERMISSION = 4201;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    private GoBackend backend;
    private TextView statusView;
    private TextView publicKeyView;
    private TextView privacyView;
    private EditText profileJsonInput;
    private Button connectButton;
    private String clientPrivateKey;
    private String clientPublicKey;
    private String wgConfigText;
    private boolean permissionPending;

    private final Tunnel tunnel = new Tunnel() {
        @Override
        public String getName() {
            return "N-VPN";
        }

        @Override
        public void onStateChange(State newState) {
            runOnUiThread(() -> showStatus("WireGuard state: " + newState));
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        backend = new GoBackend(getApplicationContext());
        buildUi();
        loadSavedProfile();
        updateRiskSignal();
        refreshButtonState();
    }

    private void buildUi() {
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(28), dp(20), dp(28));
        root.setBackgroundColor(0xFF0B1220);

        TextView title = text("N-VPN", 28, 0xFFF8FAFC, true);
        root.addView(title);
        root.addView(text("Native WireGuard client · Entry → Exit architecture", 13, 0xFF94A3B8, false));

        statusView = text("Not connected · No profile loaded", 14, 0xFFCBD5E1, true);
        statusView.setPadding(0, dp(18), 0, dp(12));
        root.addView(statusView);

        root.addView(text("1. Generate a device keypair", 17, 0xFFF1F5F9, true));
        root.addView(text("The private key stays on this device. Share only the public key with the VPN operator.", 13, 0xFF94A3B8, false));
        Button keyButton = button("Generate / Rotate Device Key");
        keyButton.setOnClickListener(v -> generateDeviceKey());
        root.addView(keyButton);

        publicKeyView = text("Public key: not generated", 12, 0xFFCBD5E1, false);
        publicKeyView.setPadding(0, dp(8), 0, dp(8));
        root.addView(publicKeyView);
        Button copyKeyButton = button("Copy Public Key");
        copyKeyButton.setOnClickListener(v -> copyPublicKey());
        root.addView(copyKeyButton);

        root.addView(text("2. Import operator enrollment profile", 17, 0xFFF1F5F9, true));
        root.addView(text("Paste the JSON returned by the private N-VPN node API. It contains your assigned tunnel address, Entry endpoint and one-time PSK, but not your private key.", 13, 0xFF94A3B8, false));
        profileJsonInput = new EditText(this);
        profileJsonInput.setTextColor(0xFFF8FAFC);
        profileJsonInput.setHintTextColor(0xFF64748B);
        profileJsonInput.setHint("Paste ClientProfile JSON here");
        profileJsonInput.setGravity(android.view.Gravity.TOP | android.view.Gravity.START);
        profileJsonInput.setMinLines(5);
        profileJsonInput.setMaxLines(10);
        profileJsonInput.setTextSize(12);
        profileJsonInput.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF10B981));
        profileJsonInput.setPadding(dp(10), dp(10), dp(10), dp(10));
        root.addView(profileJsonInput, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(160)));

        Button importButton = button("Validate and Save Encrypted Profile");
        importButton.setOnClickListener(v -> importProfile());
        root.addView(importButton);

        root.addView(text("3. System kill switch", 17, 0xFFF1F5F9, true));
        root.addView(text("Android must enforce Always-on VPN and Block connections without VPN. N-VPN will refuse to connect until both are enabled.", 13, 0xFF94A3B8, false));
        Button settingsButton = button("Open Android VPN / Lockdown Settings");
        settingsButton.setOnClickListener(v -> openVpnSettings());
        root.addView(settingsButton);

        connectButton = button("Connect");
        connectButton.setOnClickListener(v -> toggleTunnel());
        root.addView(connectButton);

        Button wipeButton = button("Disconnect and Wipe Local Profile");
        wipeButton.setOnClickListener(v -> confirmWipe());
        root.addView(wipeButton);

        privacyView = text("", 12, 0xFFFBBF24, false);
        privacyView.setPadding(0, dp(14), 0, 0);
        root.addView(privacyView);

        root.addView(text("N Tech · N-VPN Android 0.2.0", 11, 0xFF64748B, false));
        scroll.addView(root);
        setContentView(scroll);
    }

    private void generateDeviceKey() {
        try {
            if (backend.getState(tunnel) == Tunnel.State.UP) {
                showStatus("Disconnect the current tunnel before rotating its device key.");
                return;
            }
            KeyPair pair = new KeyPair();
            clientPrivateKey = pair.getPrivateKey().toBase64();
            clientPublicKey = pair.getPublicKey().toBase64();
            wgConfigText = null;
            persistLocalState();
            publicKeyView.setText("Public key: " + clientPublicKey);
            profileJsonInput.setText("");
            showStatus("New device key generated. Only the public key should be sent to the operator.");
            refreshButtonState();
        } catch (Exception e) {
            showStatus("Key generation failed: " + safeMessage(e));
        }
    }

    private void copyPublicKey() {
        if (clientPublicKey == null || clientPublicKey.isEmpty()) {
            showStatus("Generate a device key first.");
            return;
        }
        ClipboardManager clipboard = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        clipboard.setPrimaryClip(ClipData.newPlainText("N-VPN public key", clientPublicKey));
        showStatus("Public key copied. Do not share the private key.");
    }

    private void importProfile() {
        try {
            if (clientPrivateKey == null || clientPublicKey == null) {
                throw new IllegalStateException("Generate this device's keypair first.");
            }
            JSONObject profile = new JSONObject(profileJsonInput.getText().toString().trim());
            requireEquals(profile.getString("clientPublicKey"), clientPublicKey, "This profile belongs to a different device key.");
            String address = profile.getString("clientAddress");
            String ipv6Address = profile.getString("clientIpv6Address");
            if (!ipv6Address.matches("fd64:64::[0-9a-fA-F]+/128")) {
                throw new IllegalArgumentException("The assigned IPv6 client address is outside the N-VPN ULA subnet.");
            }
            String dns = profile.getString("dns");
            String endpoint = profile.getString("endpoint");
            String serverPublicKey = profile.getString("serverPublicKey");
            String psk = profile.getString("presharedKey");
            int mtu = profile.optInt("mtu", 1380);
            if (mtu < 1280 || mtu > 1420) {
                throw new IllegalArgumentException("The tunnel MTU is outside the supported safe range.");
            }
            JSONArray allowed = profile.getJSONArray("allowedIPs");
            if (allowed.length() != 2 || !"0.0.0.0/0".equals(allowed.getString(0)) || !"::/0".equals(allowed.getString(1))) {
                throw new IllegalArgumentException("This build requires full IPv4 and IPv6 routes through the VPN; split-tunnel profiles are rejected.");
            }
            if (!"10.64.0.1".equals(dns)) {
                throw new IllegalArgumentException("Unexpected DNS resolver. Expected the private Exit resolver 10.64.0.1.");
            }
            if (!address.matches("10\\.64\\.(?!0\\.1)([0-9]{1,3})\\.([0-9]{1,3})/32")) {
                throw new IllegalArgumentException("The assigned client address is outside the N-VPN client subnet.");
            }
            if (psk.length() != 44 || serverPublicKey.length() != 44 || !isValidEndpoint(endpoint)) {
                throw new IllegalArgumentException("The enrollment profile is incomplete or contains an invalid Entry endpoint.");
            }

            String candidate = "[Interface]\n"
                    + "PrivateKey = " + clientPrivateKey + "\n"
                    + "Address = " + address + ", " + ipv6Address + "\n"
                    + "DNS = " + dns + "\n"
                    + "MTU = " + mtu + "\n\n"
                    + "[Peer]\n"
                    + "PublicKey = " + serverPublicKey + "\n"
                    + "PresharedKey = " + psk + "\n"
                    + "AllowedIPs = 0.0.0.0/0, ::/0\n"
                    + "Endpoint = " + endpoint + "\n"
                    + "PersistentKeepalive = 25\n";

            Config parsed = Config.parse(new ByteArrayInputStream(candidate.getBytes(StandardCharsets.UTF_8)));
            if (parsed.getPeers().size() != 1) throw new IllegalArgumentException("Exactly one authenticated Entry peer is required.");
            if (parsed.getInterface().getAddresses().isEmpty()) throw new IllegalArgumentException("The tunnel address is missing.");
            if (parsed.getInterface().getDnsServers().size() != 1) throw new IllegalArgumentException("A single private DNS resolver is required.");
            if (!parsed.getInterface().getDnsServers().iterator().next().getHostAddress().equals("10.64.0.1")) {
                throw new IllegalArgumentException("DNS resolver validation failed.");
            }

            wgConfigText = candidate;
            persistLocalState();
            profileJsonInput.setText("");
            showStatus("Profile validated and encrypted locally. Enable Android Always-on + lockdown before connecting.");
            refreshButtonState();
        } catch (Exception e) {
            showStatus("Profile rejected: " + safeMessage(e));
        }
    }

    private void toggleTunnel() {
        try {
            if (backend.getState(tunnel) == Tunnel.State.UP) {
                executor.execute(() -> {
                    try {
                        backend.setState(tunnel, Tunnel.State.DOWN, null);
                        runOnUiThread(() -> {
                            showStatus("Tunnel disconnected.");
                            refreshButtonState();
                        });
                    } catch (Exception e) {
                        runOnUiThread(() -> showStatus("Disconnect failed: " + safeMessage(e)));
                    }
                });
                return;
            }
            if (wgConfigText == null || wgConfigText.isEmpty()) {
                showStatus("Generate a device key and import a valid server profile first.");
                return;
            }
            Intent permissionIntent = VpnService.prepare(this);
            if (permissionIntent != null) {
                permissionPending = true;
                startActivityForResult(permissionIntent, REQUEST_VPN_PERMISSION);
                return;
            }
            connectOnlyWhenLockdownIsActive();
        } catch (Exception e) {
            showStatus("Tunnel action failed: " + safeMessage(e));
        }
    }

    private void connectOnlyWhenLockdownIsActive() {
        boolean alwaysOn = false;
        boolean lockdown = false;
        try {
            alwaysOn = backend.isAlwaysOn();
            lockdown = backend.isLockdownEnabled();
        } catch (Exception ignored) {
            // The WireGuard service may not have been started by Android yet.
        }
        if (!alwaysOn || !lockdown) {
            new AlertDialog.Builder(this)
                    .setTitle("Enable the system kill switch")
                    .setMessage("Open Android VPN settings, choose N-VPN, enable Always-on VPN and turn on Block connections without VPN. Return here and press Connect again. Android controls this lockdown; N-VPN will not pretend a UI switch is a system firewall.")
                    .setPositiveButton("Open settings", (dialog, which) -> openVpnSettings())
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }

        try {
            Config config = Config.parse(new ByteArrayInputStream(wgConfigText.getBytes(StandardCharsets.UTF_8)));
            showStatus("Starting native WireGuard tunnel…");
            executor.execute(() -> {
                try {
                    backend.setState(tunnel, Tunnel.State.UP, config);
                    runOnUiThread(() -> {
                        showStatus("WireGuard tunnel is active. Exit routing and DNS still depend on the remote node health.");
                        refreshButtonState();
                    });
                } catch (Exception e) {
                    runOnUiThread(() -> showStatus("Tunnel start failed: " + safeMessage(e)));
                }
            });
        } catch (Exception e) {
            showStatus("Stored WireGuard profile is invalid: " + safeMessage(e));
        }
    }

    private void openVpnSettings() {
        try {
            startActivity(new Intent(Settings.ACTION_VPN_SETTINGS));
        } catch (Exception e) {
            showStatus("Could not open VPN settings: " + safeMessage(e));
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_VPN_PERMISSION && permissionPending) {
            permissionPending = false;
            if (resultCode == RESULT_OK) {
                showStatus("VPN permission granted. Next enable Always-on VPN and Block connections without VPN in Android settings.");
                openVpnSettings();
            } else {
                showStatus("VPN permission was not granted.");
            }
        }
    }

    private void confirmWipe() {
        new AlertDialog.Builder(this)
                .setTitle("Disconnect and wipe?")
                .setMessage("This stops the active tunnel and removes the encrypted local profile and device key. The server peer must also be revoked by the operator.")
                .setPositiveButton("Wipe", (dialog, which) -> wipeLocalProfile())
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void wipeLocalProfile() {
        executor.execute(() -> {
            try {
                if (backend.getState(tunnel) == Tunnel.State.UP) {
                    backend.setState(tunnel, Tunnel.State.DOWN, null);
                }
                SecureConfigStore.clear(this);
                clientPrivateKey = null;
                clientPublicKey = null;
                wgConfigText = null;
                runOnUiThread(() -> {
                    publicKeyView.setText("Public key: not generated");
                    showStatus("Local profile and Keystore key wiped. Ask the operator to revoke the old server peer.");
                    refreshButtonState();
                });
            } catch (Exception error) {
                runOnUiThread(() -> showStatus("Wipe incomplete; disconnect or encrypted storage removal failed: " + safeMessage(error)));
            }
        });
    }

    private void loadSavedProfile() {
        try {
            String payload = SecureConfigStore.load(this);
            if (payload == null) return;
            JSONObject saved = new JSONObject(payload);
            clientPrivateKey = saved.optString("privateKey", null);
            clientPublicKey = saved.optString("publicKey", null);
            wgConfigText = saved.optString("config", null);
            if (clientPublicKey != null) publicKeyView.setText("Public key: " + clientPublicKey);
            if (wgConfigText != null && !wgConfigText.isEmpty()) showStatus("Encrypted profile restored. Confirm Android lockdown is still enabled.");
            else if (clientPublicKey != null) showStatus("Encrypted device key restored. Enroll its public key with the operator.");
        } catch (Exception e) {
            try { SecureConfigStore.clear(this); } catch (Exception ignored) {}
            clientPrivateKey = null;
            clientPublicKey = null;
            wgConfigText = null;
            showStatus("Saved profile could not be decrypted; local encrypted data was removed where possible.");
        }
    }

    private void persistLocalState() throws Exception {
        JSONObject saved = new JSONObject();
        if (clientPrivateKey != null) saved.put("privateKey", clientPrivateKey);
        if (clientPublicKey != null) saved.put("publicKey", clientPublicKey);
        if (wgConfigText != null) saved.put("config", wgConfigText);
        SecureConfigStore.save(this, saved.toString());
    }

    private void updateRiskSignal() {
        if (RootRiskDetector.isProbablyRootedOrDebuggable()) {
            privacyView.setText("Device integrity warning: root/test-key/debug signals were detected. These checks are only risk indicators and can be bypassed; do not treat this device as trusted.");
        } else {
            privacyView.setText("Private key and imported profile are encrypted with Android Keystore. Root detection is advisory, not proof of device integrity.");
        }
    }

    private void refreshButtonState() {
        boolean connected = false;
        try { connected = backend.getState(tunnel) == Tunnel.State.UP; } catch (Exception ignored) {}
        connectButton.setText(connected ? "Disconnect" : "Connect (requires system lockdown)");
    }

    private void showStatus(String message) {
        if (statusView != null) statusView.setText(message);
    }

    private static boolean isValidEndpoint(String endpoint) {
        if (endpoint == null || endpoint.length() > 260 || endpoint.indexOf('\n') >= 0 || endpoint.indexOf('\r') >= 0) {
            return false;
        }
        java.util.regex.Matcher matcher = java.util.regex.Pattern
                .compile("^(?:\\[[0-9A-Fa-f:]+\\]|[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?):([1-9][0-9]{0,4})$")
                .matcher(endpoint);
        if (!matcher.matches()) return false;
        int separator = endpoint.lastIndexOf(':');
        try {
            int port = Integer.parseInt(endpoint.substring(separator + 1));
            return port >= 1 && port <= 65535;
        } catch (NumberFormatException error) {
            return false;
        }
    }

    private static void requireEquals(String actual, String expected, String message) {
        if (!expected.equals(actual)) throw new IllegalArgumentException(message);
    }

    private static String safeMessage(Throwable error) {
        String message = error.getMessage();
        if (message == null || message.trim().isEmpty()) return error.getClass().getSimpleName();
        return message.length() > 180 ? message.substring(0, 180) : message;
    }

    private TextView text(String value, float size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(null, android.graphics.Typeface.BOLD);
        view.setPadding(0, dp(8), 0, dp(4));
        return view;
    }

    private Button button(String label) {
        Button view = new Button(this);
        view.setText(label);
        view.setAllCaps(false);
        view.setTextColor(0xFFF8FAFC);
        view.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF047857));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(10);
        params.bottomMargin = dp(4);
        view.setLayoutParams(params);
        return view;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    @Override
    protected void onDestroy() {
        executor.shutdown();
        super.onDestroy();
    }
}
