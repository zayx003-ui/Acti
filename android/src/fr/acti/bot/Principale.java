package fr.acti.bot;

import android.Manifest;
import android.animation.ObjectAnimator;
import android.animation.PropertyValuesHolder;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.app.job.JobInfo;
import android.appwidget.AppWidgetManager;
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
import android.os.PowerManager;
import android.provider.MediaStore;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

import org.json.JSONObject;

/** Affiche la page chiffrée du bot. L'appli ne contient aucun mot de passe ni aucune clé. */
public class Principale extends Activity {
    static final String SITE = "https://zayx003-ui.github.io/Acti/";
    static final int VERSION = 13;  // à augmenter avec robot.APK quand la page a besoin d'une appli plus récente
    private WebView web;
    private ValueCallback<Uri[]> choixFichier;
    private String ecran = "";
    private Button reessayer;
    private ImageView accueil;
    private ObjectAnimator respire;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#000000"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.addJavascriptInterface(new Pont(), "Acti");
        web.setWebChromeClient(new WebChromeClient() {  // image pour l'IA, ou sauvegarde à reprendre
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> retour, FileChooserParams p) {
                if (choixFichier != null) choixFichier.onReceiveValue(null);
                choixFichier = retour;
                try {
                    String[] a = p.getAcceptTypes();
                    boolean image = a != null && a.length > 0 && a[0].startsWith("image");
                    startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(image ? "image/*" : "*/*"), 8);
                } catch (RuntimeException e) {
                    choixFichier = null;
                    return false;
                }
                return true;
            }
        });
        lireEcran(getIntent());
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
            public void onPageFinished(WebView v, String url) {
                cacherAccueil();
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    cacherAccueil();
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
            web.loadUrl(frais());
        });
        FrameLayout f = new FrameLayout(this);
        f.addView(web);
        f.addView(reessayer, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        accueil = new ImageView(this);
        accueil.setImageResource(R.drawable.icone_avant);
        int cote = Math.round(240 * getResources().getDisplayMetrics().density);
        f.addView(accueil, new FrameLayout.LayoutParams(cote, cote, Gravity.CENTER));
        accueil.setAlpha(0f);
        accueil.animate().alpha(1f).setDuration(250).withEndAction(() -> {
            if (accueil == null) return;
            respire = ObjectAnimator.ofPropertyValuesHolder(accueil, PropertyValuesHolder.ofFloat("scaleX", 1f, 1.05f), PropertyValuesHolder.ofFloat("scaleY", 1f, 1.05f));
            respire.setDuration(700);
            respire.setRepeatMode(ValueAnimator.REVERSE);
            respire.setRepeatCount(ValueAnimator.INFINITE);
            respire.start();
        });
        web.setAlpha(0f);
        setContentView(f);
        web.loadUrl(frais() + (ecran.isEmpty() ? "" : "#" + Uri.encode(ecran)));
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        JobScheduler js = getSystemService(JobScheduler.class);
        if (js.getPendingJob(1) == null)
            js.schedule(new JobInfo.Builder(1, new ComponentName(this, Veille.class))
                    .setPeriodic(15 * 60_000L).setPersisted(true).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build());
        Suivi.demarrer(this);
    }

    /** Adresse toujours neuve : le téléphone ne ressort jamais une vieille page gardée en mémoire. */
    static String frais() {
        return SITE + "?" + System.currentTimeMillis() / 1000;
    }

    /** Raccourci de l'icône : seuls ces écrans existent. */
    private void lireEcran(Intent i) {
        Uri u = i == null ? null : i.getData();
        String e = u == null || !"acti".equals(u.getScheme()) ? "" : String.valueOf(u.getLastPathSegment());
        ecran = e.matches("Solde|Marché|Assistant|Argent|Scalper|Historique") ? e : "";
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        lireEcran(i);
        if (!ecran.isEmpty()) dire("window.PAGE&&document.getElementById('app')&&!document.getElementById('app').hidden?PAGE.aller('" + ecran + "'):location.hash=encodeURIComponent('" + ecran + "')");
        ecran = "";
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
        if (voix != null) voix.shutdown();
        web.destroy();
        super.onDestroy();
    }

    /** Logo affiché pendant le chargement, puis fondu vers la page. */
    private void cacherAccueil() {
        if (accueil == null) return;
        ImageView a = accueil;
        accueil = null;
        if (respire != null) respire.cancel();
        web.animate().alpha(1f).setDuration(220);
        a.animate().alpha(0f).setDuration(220).withEndAction(() -> ((ViewGroup) a.getParent()).removeView(a));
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
    private TextToSpeech voix;

    /** Lecture à voix haute, avec la voix française du téléphone. */
    private void lire(String t) {
        if (voix != null) {
            voix.speak(t, TextToSpeech.QUEUE_FLUSH, null, "pepite");
            return;
        }
        voix = new TextToSpeech(this, etat -> {
            if (etat != TextToSpeech.SUCCESS || voix == null) return;
            voix.setLanguage(Locale.FRANCE);
            voix.setPitch(1.55f);  // la voix de Pépite : plus aiguë et un peu plus vive
            voix.setSpeechRate(1.08f);
            voix.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override
                public void onStart(String id) { }

                @Override
                public void onDone(String id) {
                    dire("window.voixFinie&&voixFinie()");
                }

                @Override
                public void onError(String id) { }
            });
            voix.speak(t, TextToSpeech.QUEUE_FLUSH, null, "pepite");
        });
    }

    /** Retour de la dictée : le texte est mis dans la case, jamais envoyé tout seul. */
    @Override
    protected void onActivityResult(int code, int resultat, Intent d) {
        super.onActivityResult(code, resultat, d);
        if (code == 8) {
            if (choixFichier != null) choixFichier.onReceiveValue(resultat == RESULT_OK && d != null && d.getData() != null ? new Uri[]{d.getData()} : null);
            choixFichier = null;
            return;
        }
        ArrayList<String> r = code == 7 && resultat == RESULT_OK && d != null ? d.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS) : null;
        if (code == 7) dire("window.micro&&micro(" + JSONObject.quote(r != null && !r.isEmpty() ? r.get(0) : "") + ")");
    }

    private class Pont {
        @JavascriptInterface
        public int version() {
            return VERSION;
        }

        /** Pose un widget sur l'écran d'accueil : le téléphone demande confirmation. */
        @JavascriptInterface
        public boolean widget(boolean pepite) {
            AppWidgetManager m = getSystemService(AppWidgetManager.class);
            try {
                return m != null && m.isRequestPinAppWidgetSupported()
                        && m.requestPinAppWidget(new ComponentName(Principale.this, pepite ? WidgetPepite.class : WidgetSolde.class), null, null);
            } catch (RuntimeException e) {
                return false;
            }
        }

        /** Le grand widget animé. */
        @JavascriptInterface
        public boolean widgetGrand() {
            AppWidgetManager m = getSystemService(AppWidgetManager.class);
            try {
                return m != null && m.isRequestPinAppWidgetSupported() && m.requestPinAppWidget(new ComponentName(Principale.this, WidgetGrand.class), null, null);
            } catch (RuntimeException e) {
                return false;
            }
        }

        /** Bougies de Revolut X pour le graphique du Scalper : la page n'a pas le droit de les lire elle-même. Réponse dans SCALP.recu. */
        @JavascriptInterface
        public void bougies(String k, int m) {
            if (k == null || !k.matches("[A-Z]{2,6}") || m < 1 || m > 60) return;
            new Thread(() -> {
                String l = "null";
                try {
                    l = Scalpeur.enTexte(k, m);
                } catch (Exception e) { /* la page réessaiera */ }
                dire("window.SCALP&&SCALP.recu('" + k + "'," + m + "," + l + ")");
            }).start();
        }

        /** Crypto et durée choisies dans le Scalper : le grand widget montre la même. Aucun montant ici. */
        @JavascriptInterface
        public void choix(String x) {
            if (x == null || x.length() > 200) return;
            android.content.SharedPreferences p = getSharedPreferences("acti", MODE_PRIVATE);
            if (x.equals(p.getString("scalp_choix", ""))) return;
            p.edit().putString("scalp_choix", x).apply();
            new Thread(() -> WidgetGrand.rafraichir(Principale.this, true)).start();
        }

        /** Page d'infos de l'appli : démarrage automatique, batterie, raccourcis. */
        @JavascriptInterface
        public void infos() {
            runOnUiThread(() -> startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))));
        }

        /** Suivi en direct des ordres de la grille. Android demande une notification toujours visible, et le droit de tourner écran éteint. */
        @JavascriptInterface
        public void direct(boolean oui) {
            runOnUiThread(() -> {
                getSharedPreferences("acti", MODE_PRIVATE).edit().putBoolean("direct", oui).apply();
                if (!oui) {
                    Suivi.reveiller(Principale.this);
                    return;
                }
                Suivi.demarrer(Principale.this);
                if (!getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName())) {
                    try {
                        startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())));
                    } catch (RuntimeException e) { /* réglage absent : la page explique le chemin à la main */ }
                }
            });
        }

        /** Cryptos à surveiller avec SuperTrend. Vide : plus rien. Aucun montant ici. */
        @JavascriptInterface
        public void scalp(String l) {
            if (l == null || l.length() > 1000) return;
            runOnUiThread(() -> {
                boolean avant = Scalpeur.voulu(Principale.this);
                getSharedPreferences("acti", MODE_PRIVATE).edit().putString("scalp", l).apply();
                if (l.isEmpty()) {
                    if (avant) Suivi.reveiller(Principale.this);
                    return;
                }
                Suivi.demarrer(Principale.this);
                if (!avant && !getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName())) {
                    try {
                        startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())));
                    } catch (RuntimeException e) { /* réglage absent */ }
                }
            });
        }

        @JavascriptInterface
        public void scalpEssai() {
            runOnUiThread(() -> {
                Scalpeur.canal(Principale.this);
                new Scalpeur(Principale.this).essayer();
            });
        }

        @JavascriptInterface
        public boolean directEtat() {
            return Suivi.voulu(Principale.this);
        }

        @JavascriptInterface
        public void taire() {
            runOnUiThread(() -> {
                if (voix != null) voix.stop();
            });
        }

        /** Montants cachés dans la page : cachés aussi sur le widget. */
        @JavascriptInterface
        public void discret(boolean oui) {
            getSharedPreferences("acti", MODE_PRIVATE).edit().putBoolean("discret", oui).apply();
            WidgetSolde.dessiner(Principale.this);
        }

        @JavascriptInterface
        public boolean enregistrerFichier(String nom, String texte) {
            return nom != null && nom.matches("[a-z_]{1,40}\\.json") && texte != null && texte.length() < 3_000_000 && ecrire(nom, "application/json", texte);
        }

        @JavascriptInterface
        public void parler(String t) {
            if (t != null && !t.isEmpty()) runOnUiThread(() -> lire(t.length() > 3000 ? t.substring(0, 3000) : t));
        }

        @JavascriptInterface
        public void ecouter() {
            runOnUiThread(() -> {
                try {
                    startActivityForResult(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "fr-FR").putExtra(RecognizerIntent.EXTRA_PROMPT, "Je t'écoute, chef"), 7);
                } catch (RuntimeException e) {
                    dire("avis('Ton téléphone n\\'a pas de dictée vocale.')");
                }
            });
        }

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
                web.setBackgroundColor(Color.parseColor(clair ? "#ffffff" : "#000000"));
                getWindow().setStatusBarColor(Color.parseColor(clair ? "#ffffff" : "#000000"));
                getWindow().setNavigationBarColor(Color.parseColor(clair ? "#ffffff" : "#000000"));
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
            return nom != null && nom.matches("[a-z_]{1,40}\\.csv") && ecrire(nom, "text/csv", texte);
        }

        private boolean ecrire(String nom, String type, String texte) {
            if (Build.VERSION.SDK_INT < 29) return false;
            try {
                ContentValues v = new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME, nom);
                v.put(MediaStore.Downloads.MIME_TYPE, type);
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
