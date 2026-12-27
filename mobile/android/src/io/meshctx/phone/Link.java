package io.meshctx.phone;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.*;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import javax.net.ssl.*;
import org.json.*;

final class Link {
    static final String KEY = "meshctx.mobile.v1";
    static final int ENCODING = Base64.NO_WRAP;
    final SharedPreferences prefs;
    final KeyStore store;
    final JSONObject words;

    Link(Context context) throws Exception {
        prefs = context.getSharedPreferences("private", Context.MODE_PRIVATE);
        store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        JSONObject all = read(context.getAssets().open("words.json"));
        String lang = prefs.getString("locale", Locale.getDefault().getLanguage());
        if (lang.equals("iw")) lang = "he";
        words = all.getJSONObject(all.has(lang) ? lang : "en");
    }

    private SecretKey key() throws Exception {
        if (store.containsAlias(KEY)) return (SecretKey)store.getKey(KEY, null);
        KeyGenerator gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(KEY,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return gen.generateKey();
    }

    void save(JSONObject state) throws Exception {
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE, key());
        String blob = Base64.encodeToString(c.getIV(), ENCODING) + "." +
                Base64.encodeToString(c.doFinal(state.toString().getBytes(StandardCharsets.UTF_8)), ENCODING);
        if (!prefs.edit().putString("session", blob).commit()) throw new IOException("storage");
    }

    JSONObject restore() throws Exception {
        String blob = prefs.getString("session", "");
        if (blob.isEmpty()) return null;
        int pos = blob.indexOf('.');
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128,
                Base64.decode(blob.substring(0,pos), ENCODING)));
        return new JSONObject(new String(c.doFinal(Base64.decode(blob.substring(pos+1),ENCODING)),
                StandardCharsets.UTF_8));
    }

    void clear() throws Exception {
        prefs.edit().remove("session").commit();
        if (store.containsAlias(KEY)) store.deleteEntry(KEY);
    }

    static JSONObject read(InputStream input) throws Exception {
        try (InputStream in = input; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] block = new byte[8192];
            int n;
            while ((n = in.read(block)) != -1) {
                if (out.size() + n > 1500000) throw new IOException("size");
                out.write(block,0,n);
            }
            return new JSONObject(out.toString("UTF-8"));
        }
    }

    static JSONObject parse(String raw) throws Exception {
        if (raw.length()>1024) throw new IOException("pairing data");
        JSONObject j = new JSONObject(raw);
        String host = j.getString("host");
        int port = j.getInt("port");
        if (j.getInt("v")!=1 || !host.matches("[0-9]{1,3}([.][0-9]{1,3}){3}") ||
                port<1024 || port>65535 || !j.getString("pin").matches("[0-9a-f]{64}") ||
                !j.getString("code").matches("[a-zA-Z0-9_-]{43}")) throw new IOException("format");
        String[] parts = host.split("[.]");
        for (String part:parts) {
            int value = Integer.parseInt(part);
            if (value>255 || !String.valueOf(value).equals(part)) throw new IOException("address");
        }
        int a = Integer.parseInt(parts[0]), b = Integer.parseInt(parts[1]);
        if (!(a==10 || a==172 && b>=16 && b<32 || a==192 && b==168 ||
              a==100 && b>=64 && b<128 || host.equals("127.0.0.1"))) throw new IOException("address");
        return new JSONObject().put("host",host).put("port",port).put("pin",j.getString("pin"))
                .put("code",j.getString("code"));
    }

    static class Rejected extends IOException {}
    static class Conflict extends IOException {}

    // A private LAN CA cannot be assumed. Pin the exact QR-authorized leaf.
    // HTTPS also verifies the IP SAN. Never follow redirects with a credential.
    static final class Pin implements X509TrustManager {
        final byte[] pin = new byte[32];
        Pin(String hex) {
            for (int i=0;i<32;i++) pin[i]=(byte)Integer.parseInt(hex.substring(i*2,i*2+2),16);
        }
        public void checkServerTrusted(X509Certificate[] chain,String authType) throws CertificateException {
            if (chain==null || chain.length!=1) throw new CertificateException("chain");
            try {
                chain[0].checkValidity();
                if (!MessageDigest.isEqual(pin,MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded())))
                    throw new CertificateException("pairing changed");
                chain[0].verify(chain[0].getPublicKey());
            } catch (GeneralSecurityException ex) {throw new CertificateException(ex);}
        }
        public void checkClientTrusted(X509Certificate[] c,String t)throws CertificateException {
            throw new CertificateException("not a server");
        }
        public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
    }

    static final class Wait {
        volatile boolean cancelled;
        volatile HttpsURLConnection connection;
        void cancel(){
            cancelled=true;
            HttpsURLConnection c=connection;
            if(c!=null)c.disconnect();
        }
    }

    static JSONObject call(JSONObject endpoint, boolean pair, JSONObject body) throws Exception {
        return call(endpoint,pair,body,null);
    }
    static JSONObject call(JSONObject endpoint, boolean pair, JSONObject body, Wait wait) throws Exception {
        URL url = new URL("https",endpoint.getString("host"),endpoint.getInt("port"),
                pair?"/v1/pair":"/v1/sync");
        SSLContext context=SSLContext.getInstance("TLS");
        context.init(null,new TrustManager[]{new Pin(endpoint.getString("pin"))},null);
        HttpsURLConnection conn=(HttpsURLConnection)url.openConnection(java.net.Proxy.NO_PROXY);
        try {
            if(wait!=null){
                wait.connection=conn;
                if(wait.cancelled)throw new InterruptedIOException();
            }
            conn.setSSLSocketFactory(context.getSocketFactory());
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(5000);
            JSONObject post=body.optJSONObject("post");
            conn.setReadTimeout(post!=null && post.optBoolean("extract") ? 90000 : 7000+body.optInt("wait")*1000);
            conn.setUseCaches(false);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type","application/json");
            // A pinned TLS context is scoped to one exchange. Do not pool its idle socket.
            conn.setRequestProperty("Connection","close");
            if(!pair){
                conn.setRequestProperty("Authorization","Bearer "+endpoint.getString("token"));
                conn.setRequestProperty("X-MeshCtx-Chooser","1");
            }
            byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);
            conn.setDoOutput(true);
            conn.setFixedLengthStreamingMode(bytes.length);
            try (OutputStream out=conn.getOutputStream()){out.write(bytes);}
            int code=conn.getResponseCode();
            if(code==401) throw new Rejected();
            if(code==409 || code==422 || code==413) throw new Conflict();
            if(code!=200) throw new IOException("HTTP "+code);
            return read(conn.getInputStream());
        } finally {if(wait!=null)wait.connection=null;conn.disconnect();}
    }
}
