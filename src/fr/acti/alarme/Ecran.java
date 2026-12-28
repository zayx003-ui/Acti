package fr.acti.alarme;

import android.Manifest;
import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** L'unique écran : allumer, choisir, voir les derniers signaux. */
public class Ecran extends Activity {
    private static final int BLANC = 0xFFF4F5F7, GRIS = 0xFF9BA1AC, CASE = 0xFF1B1E25, ROUGE = 0xFFD63A46, VERT = 0xFF0B8F6A;
    private SharedPreferences p;
    private LinearLayout page;
    private ScrollView vue;
    private final BroadcastReceiver maj = new BroadcastReceiver() {
        @Override
        public void onReceive(Context c, Intent i) {
            dessiner();
        }
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        p = Garde.pref(this);
        vue = new ScrollView(this);
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(20), dp(18), dp(32));
        vue.addView(page);
        vue.setOnApplyWindowInsetsListener((v, x) -> {
            v.setPadding(0, x.getSystemWindowInsetTop(), 0, x.getSystemWindowInsetBottom());
            return x;
        });
        setContentView(vue);
        Garde.canaux(this);
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != 0) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
    }

    @Override
    protected void onResume() {
        super.onResume();
        IntentFilter f = new IntentFilter("fr.acti.alarme.MAJ");
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(maj, f, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(maj, f);
        Garde.demarrer(this);
        dessiner();
    }

    @Override
    protected void onPause() {
        unregisterReceiver(maj);
        super.onPause();
    }

    @Override
    public void onRequestPermissionsResult(int c, String[] n, int[] r) {
        dessiner();
    }

    private int dp(int x) {
        return Math.round(x * getResources().getDisplayMetrics().density);
    }

    private TextView texte(String s, int taille, int couleur, boolean gras) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(taille);
        t.setTextColor(couleur);
        t.setLineSpacing(0, 1.15f);
        if (gras) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        return t;
    }

    private void mettre(View v, int haut) {
        LinearLayout.LayoutParams l = new LinearLayout.LayoutParams(-1, -2);
        l.topMargin = dp(haut);
        page.addView(v, l);
    }

    private TextView bouton(String s, int fond, int couleur, Runnable r) {
        TextView t = texte(s, 15, couleur, true);
        t.setGravity(Gravity.CENTER);
        t.setMinHeight(dp(48));
        t.setPadding(dp(8), dp(8), dp(8), dp(8));
        GradientDrawable g = new GradientDrawable();
        g.setColor(fond);
        g.setCornerRadius(dp(10));
        t.setBackground(g);
        t.setClickable(true);
        t.setFocusable(true);
        t.setOnClickListener(v -> {
            r.run();
            dessiner();
        });
        return t;
    }

    private TextView choix(String nom, String cle, boolean defaut) {
        boolean on = p.getBoolean(cle, defaut);
        TextView t = bouton(nom, on ? BLANC : CASE, on ? 0xFF111317 : GRIS, () -> p.edit().putBoolean(cle, !p.getBoolean(cle, defaut)).apply());
        t.setContentDescription(nom + (on ? ", choisi" : ", pas choisi"));
        return t;
    }

    private void rangee(int colonnes, int haut, View... v) {
        GridLayout g = new GridLayout(this);
        g.setColumnCount(colonnes);
        for (int i = 0; i < v.length; i++) {
            GridLayout.LayoutParams l = new GridLayout.LayoutParams(GridLayout.spec(i / colonnes), GridLayout.spec(i % colonnes, 1f));
            l.width = 0;
            l.setMargins(i % colonnes == 0 ? 0 : dp(4), dp(4), i % colonnes == colonnes - 1 ? 0 : dp(4), dp(4));
            g.addView(v[i], l);
        }
        mettre(g, haut);
    }

    private void dessiner() {
        int y = vue.getScrollY();
        page.removeAllViews();
        boolean on = p.getBoolean("allumee", false);
        mettre(texte("Alarme de trading", 26, BLANC, true), 0);
        mettre(texte(on ? (Garde.etat.isEmpty() ? "Je démarre…" : Garde.etat) : "Éteinte. Tu ne reçois rien.", 15, GRIS, false), 4);
        mettre(bouton(on ? "Éteindre l'alarme" : "Allumer l'alarme", on ? CASE : BLANC, on ? BLANC : 0xFF111317, () -> {
            p.edit().putBoolean("allumee", !on).apply();
            if (on) stopService(new Intent(this, Garde.class));
            else {
                Garde.demarrer(this);
                Reveil.prevoir(this);
            }
        }), 14);
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != 0)
            mettre(bouton("Autorise les notifications", ROUGE, 0xFFFFFFFF, () -> startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName()))), 8);
        if (!getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName()))
            mettre(bouton("Laisse-la tourner écran éteint", ROUGE, 0xFFFFFFFF, () -> startActivity(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())))), 8);

        mettre(texte("Préviens-moi pour", 18, BLANC, true), 26);
        rangee(2, 6, choix("SELL", "sell", true), choix("BUY", "buy", false));
        mettre(texte("Bougies de", 18, BLANC, true), 20);
        rangee(3, 6, choix("1 min", "m_1", true), choix("5 min", "m_5", true), choix("15 min", "m_15", true));
        rangee(1, 12, choix("Sans son la nuit (22 h à 8 h)", "nuit", true));
        rangee(1, 0, bouton("Essayer une notification", CASE, BLANC, () -> Garde.prevenir(this, new String[]{"BTC", "Bitcoin (essai, faux signal)"}, 15, -1, 100, 101, 97.5, 2.5, false)));

        mettre(texte("Derniers signaux", 18, BLANC, true), 26);
        int g = p.getInt("gagnes", 0), d = p.getInt("perdus", 0);
        mettre(texte(g + d == 0 ? "Je note si chaque signal touche son but ou son stop. Le compte s'affichera ici." : "Finis : " + (g + d) + "   Gagnés : " + g + "   Perdus : " + d + "\nIl faut plus d'un gagné sur trois, avant les frais.", 15, GRIS, false), 4);
        try {
            JSONArray a = new JSONArray(p.getString("signaux", "[]"));
            SimpleDateFormat f = new SimpleDateFormat("d MMM HH:mm", Locale.FRANCE);
            for (int i = 0; i < Math.min(12, a.length()); i++) {
                JSONObject x = a.getJSONObject(i);
                int r = x.getInt("r");
                mettre(texte((x.getInt("s") < 0 ? "SELL " : "BUY ") + x.getString("n") + ", " + x.getInt("m") + " min : " + (r > 0 ? "gagné" : r < 0 ? "perdu" : "en cours"), 15, r > 0 ? 0xFF3CC79A : r < 0 ? 0xFFFF7A84 : BLANC, true), 12);
                mettre(texte(f.format(new Date(x.getLong("t"))) + ", à " + Garde.prix(x.getDouble("e")), 13, GRIS, false), 1);
            }
        } catch (Exception e) { /* rien à montrer */ }

        mettre(texte("Cryptos", 18, BLANC, true), 26);
        View[] v = new View[Marche.CRYPTOS.length];
        for (int i = 0; i < v.length; i++) v[i] = choix(Marche.CRYPTOS[i][0], "c_" + Marche.CRYPTOS[i][0], true);
        rangee(4, 6, v);
        mettre(texte("Prix de Binance. L'appli ne connaît aucun compte et ne passe aucun ordre. Un signal n'est pas une garantie : dans mes essais, cette méthode perdait après les frais.", 13, GRIS, false), 18);
        vue.post(() -> vue.scrollTo(0, y));
    }
}
