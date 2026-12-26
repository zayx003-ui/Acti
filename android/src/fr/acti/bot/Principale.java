package fr.acti.bot;

import android.Manifest;
import android.app.Activity;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.ContentValues;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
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

/** Affiche la page chiffrée du bot. L'appli ne contient aucun mot de passe ni aucune clé. */
public class Principale extends Activity {
    static final String SITE = "https://zayx003-ui.github.io/Acti/";
    private WebView web;
    private Button reessayer;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0c0e0f"));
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

    /** Une fois la page ouverte, elle confie à l'appli la clé qui sert UNIQUEMENT à lire les notifications. */
    private class Pont {
        @JavascriptInterface
        public void notif(String cle) {
            if (cle != null && cle.matches("[A-Za-z0-9+/=]{44}"))
                getSharedPreferences("acti", MODE_PRIVATE).edit().putString("cle", cle).apply();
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
