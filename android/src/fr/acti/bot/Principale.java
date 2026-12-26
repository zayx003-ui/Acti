package fr.acti.bot;

import android.Manifest;
import android.app.Activity;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.ContentValues;
import android.content.Intent;
import android.graphics.Color;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.provider.MediaStore;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

import org.json.JSONObject;

/** Affiche la page chiffrée du bot. L'appli ne contient aucun mot de passe ni aucune clé. */
public class Principale extends Activity {
    static final String SITE = "https://zayx003-ui.github.io/Acti/";
    private WebView web;
    private Button reessayer;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0b0c0d"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.addJavascriptInterface(new Pont(), "Acti");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (chezNous(r.getUrl())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()));  // GitHub, Revolut X : vrai navigateur
                } catch (RuntimeException e) { /* aucun navigateur */ }
                return true;
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    v.setVisibility(View.GONE);
                    reessayer.setVisibility(View.VISIBLE);
                }
            }
        });
        reessayer = new Button(this);
        reessayer.setText("Pas de connexion. Réessayer");
        reessayer.setVisibility(View.GONE);
        reessayer.setOnClickListener(v -> {
            reessayer.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
            web.loadUrl(SITE);
        });
        FrameLayout f = new FrameLayout(this);
        f.addView(web);
        f.addView(reessayer, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        setContentView(f);
        web.loadUrl(SITE);
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        JobScheduler js = getSystemService(JobScheduler.class);
        if (js.getPendingJob(1) == null)
            js.schedule(new JobInfo.Builder(1, new ComponentName(this, Veille.class))
                    .setPeriodic(15 * 60_000L).setPersisted(true).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build());
    }

    static boolean chezNous(Uri u) {
        return "https".equals(u.getScheme()) && "zayx003-ui.github.io".equals(u.getHost())
                && u.getPath() != null && u.getPath().startsWith("/Acti/");
    }

    @Override
    public void onBackPressed() {
        moveTaskToBack(true);
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    private void dire(String js) {
        runOnUiThread(() -> {
            if (chezNous(Uri.parse(String.valueOf(web.getUrl())))) web.evaluateJavascript(js, null);
        });
    }

    private boolean empreintePossible() {
        return Build.VERSION.SDK_INT >= 30 && getSystemService(BiometricManager.class)
                .canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) == BiometricManager.BIOMETRIC_SUCCESS;
    }

    private void oublierEmpreinte() {
        getSharedPreferences("acti", MODE_PRIVATE).edit().remove("coffre").apply();
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            ks.deleteEntry("empreinte");
        } catch (Exception e) { /* rien à effacer */ }
    }

    /** Demande l'empreinte, qui seule débloque la clé du coffre, puis chiffre (mdp fourni) ou déchiffre (mdp nul). */
    private void empreinte(String mdp) {
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            if (mdp != null) {
                oublierEmpreinte();
                KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
                g.init(new KeyGenParameterSpec.Builder("empreinte", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                        .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                        .setKeySize(256).setUserAuthenticationRequired(true).setInvalidatedByBiometricEnrollment(true).build());
                c.init(Cipher.ENCRYPT_MODE, g.generateKey());
            } else {
                KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
                ks.load(null);
                byte[] d = Base64.decode(getSharedPreferences("acti", MODE_PRIVATE).getString("coffre", ""), Base64.NO_WRAP);
                c.init(Cipher.DECRYPT_MODE, (SecretKey) ks.getKey("empreinte", null), new GCMParameterSpec(128, d, 0, 12));
            }
            new BiometricPrompt.Builder(this).setTitle(mdp != null ? "Activer l'empreinte" : "Ouvrir ACTI")
                    .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                    .setNegativeButton(mdp != null ? "Annuler" : "Mot de passe", getMainExecutor(), (x, y) -> { }).build()
                    .authenticate(new BiometricPrompt.CryptoObject(c), new CancellationSignal(), getMainExecutor(),
                            new BiometricPrompt.AuthenticationCallback() {
                                @Override
                                public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                                    fini(mdp, r.getCryptoObject().getCipher());
                                }
                            });
        } catch (Exception e) {  // nouvelle empreinte ajoutée au téléphone : Android détruit la clé, on repasse au mot de passe
            oublierEmpreinte();
            if (mdp != null) dire("empreinteFaite(false)");
        }
    }

    private void fini(String mdp, Cipher c) {
        try {
            if (mdp != null) {
                byte[] x = c.doFinal(mdp.getBytes(StandardCharsets.UTF_8)), iv = c.getIV(), t = new byte[12 + x.length];
                System.arraycopy(iv, 0, t, 0, 12);
                System.arraycopy(x, 0, t, 12, x.length);
                getSharedPreferences("acti", MODE_PRIVATE).edit().putString("coffre", Base64.encodeToString(t, Base64.NO_WRAP)).apply();
                dire("empreinteFaite(true)");
            } else {
                byte[] d = Base64.decode(getSharedPreferences("acti", MODE_PRIVATE).getString("coffre", ""), Base64.NO_WRAP);
                dire("empreinteOuverte(" + JSONObject.quote(new String(c.doFinal(d, 12, d.length - 12), StandardCharsets.UTF_8)) + ")");
            }
        } catch (Exception e) {
            oublierEmpreinte();
        }
    }

    /** Une fois la page ouverte, elle confie à l'appli la clé qui sert UNIQUEMENT à lire les notifications. */
    private class Pont {
        @JavascriptInterface
        public void notif(String cle) {
            if (cle != null && cle.matches("[A-Za-z0-9+/=]{44}"))
                getSharedPreferences("acti", MODE_PRIVATE).edit().putString("cle", cle).apply();
        }

        @JavascriptInterface
        public String empreinteEtat() {
            return !empreintePossible() ? "absente" : getSharedPreferences("acti", MODE_PRIVATE).contains("coffre") ? "oui" : "non";
        }

        @JavascriptInterface
        public void empreinteGarder(String mdp) {
            if (mdp != null && !mdp.isEmpty() && empreintePossible()) runOnUiThread(() -> empreinte(mdp));
        }

        @JavascriptInterface
        public void empreinteOuvrir() {
            if ("oui".equals(empreinteEtat())) runOnUiThread(() -> empreinte(null));
        }

        @JavascriptInterface
        public void empreinteOublier() {
            oublierEmpreinte();
        }

        /** Barres du téléphone aux couleurs du thème choisi. */
        @JavascriptInterface
        public void theme(boolean clair) {
            runOnUiThread(() -> {
                web.setBackgroundColor(Color.parseColor(clair ? "#f3f3f1" : "#0b0c0d"));
                getWindow().setStatusBarColor(Color.parseColor(clair ? "#f3f3f1" : "#0b0c0d"));
                getWindow().setNavigationBarColor(Color.parseColor(clair ? "#ffffff" : "#141618"));
                getWindow().getDecorView().setSystemUiVisibility(clair ? View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : 0);
            });
        }

        /** Code GitHub gardé seulement si l'utilisateur active le réveil. Vide = on l'efface. */
        @JavascriptInterface
        public void reveil(String jeton) {
            boolean ok = jeton != null && jeton.matches("[A-Za-z0-9_]{20,255}");
            getSharedPreferences("acti", MODE_PRIVATE).edit().putString("jeton", ok ? jeton : null).apply();
        }

        @JavascriptInterface
        public boolean enregistrer(String nom, String texte) {
            if (Build.VERSION.SDK_INT < 29 || nom == null || !nom.matches("[a-z_]{1,40}\\.csv")) return false;
            try {
                ContentValues v = new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME, nom);
                v.put(MediaStore.Downloads.MIME_TYPE, "text/csv");
                Uri u = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                try (OutputStream o = getContentResolver().openOutputStream(u)) {
                    o.write(texte.getBytes(StandardCharsets.UTF_8));
                }
                return true;
            } catch (Exception e) {
                return false;
            }
        }
    }
}
