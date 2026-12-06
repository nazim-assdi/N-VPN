package com.ntech.nvpn;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SecureConfigStore {
    private static final String PREFS = "nvpn_secure_store";
    private static final String VALUE_KEY = "encrypted_payload";
    private static final String KEY_ALIAS = "n-vpn-profile-aes-gcm-v1";
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;

    private SecureConfigStore() {}

    static void save(Context context, String plaintext) throws Exception {
        SecretKey key = getOrCreateKey();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key);
        byte[] iv = cipher.getIV();
        byte[] ciphertext = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));
        ByteBuffer buffer = ByteBuffer.allocate(iv.length + ciphertext.length);
        buffer.put(iv);
        buffer.put(ciphertext);
        boolean saved = prefs(context).edit()
                .putString(VALUE_KEY, Base64.encodeToString(buffer.array(), Base64.NO_WRAP))
                .commit();
        if (!saved) throw new IllegalStateException("Encrypted profile storage failed");
    }

    static String load(Context context) throws Exception {
        String encoded = prefs(context).getString(VALUE_KEY, null);
        if (encoded == null || encoded.isEmpty()) return null;
        byte[] all = Base64.decode(encoded, Base64.NO_WRAP);
        if (all.length <= IV_BYTES) throw new IllegalStateException("Encrypted profile is invalid");
        byte[] iv = new byte[IV_BYTES];
        byte[] ciphertext = new byte[all.length - IV_BYTES];
        System.arraycopy(all, 0, iv, 0, iv.length);
        System.arraycopy(all, iv.length, ciphertext, 0, ciphertext.length);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), new GCMParameterSpec(TAG_BITS, iv));
        byte[] plaintext = cipher.doFinal(ciphertext);
        try {
            return new String(plaintext, StandardCharsets.UTF_8);
        } finally {
            java.util.Arrays.fill(plaintext, (byte) 0);
            java.util.Arrays.fill(ciphertext, (byte) 0);
            java.util.Arrays.fill(all, (byte) 0);
        }
    }

    static void clear(Context context) throws Exception {
        if (!prefs(context).edit().remove(VALUE_KEY).commit()) {
            throw new IllegalStateException("Encrypted profile could not be removed from local storage");
        }
        KeyStore keyStore = KeyStore.getInstance("AndroidKeyStore");
        keyStore.load(null);
        if (keyStore.containsAlias(KEY_ALIAS)) {
            keyStore.deleteEntry(KEY_ALIAS);
        }
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private static SecretKey getOrCreateKey() throws Exception {
        KeyStore keyStore = KeyStore.getInstance("AndroidKeyStore");
        keyStore.load(null);
        if (keyStore.containsAlias(KEY_ALIAS)) {
            return (SecretKey) keyStore.getKey(KEY_ALIAS, null);
        }
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        KeyGenParameterSpec spec = new KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .setKeySize(256)
                .build();
        generator.init(spec);
        return generator.generateKey();
    }
}
