package fr.acti.bot;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.net.Uri;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.NumberFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** Prévient dès que SuperTrend passe en BUY, et réveille le bot si la personne a allumé l'Auto. Il ne lit que des prix publics (Kraken) : il ne peut ni acheter, ni vendre. */
class Scalpeur {
    private final Context c;
    private final SharedPreferences pref;
    private final Map<String, Long> lu = new HashMap<>();  // dernière bougie finie déjà regardée
    private long stopVu, rappel;  // rappel : deuxième réveil du bot, au cas où GitHub oublie le premier

    Scalpeur(Context c) {
        this.c = c;
        pref = c.getSharedPreferences("acti", Context.MODE_PRIVATE);
    }

    static boolean voulu(Context c) {
        return !c.getSharedPreferences("acti", Context.MODE_PRIVATE).getString("scalp", "").isEmpty();
    }

    /** « Solana et Pepe », pour la notification fixe. */
    static String noms(Context c) {
        StringBuilder s = new StringBuilder();
        try {
            JSONArray l = new JSONArray(c.getSharedPreferences("acti", Context.MODE_PRIVATE).getString("scalp", "[]"));
            for (int i = 0; i < l.length(); i++) s.append(i == 0 ? "" : i == l.length() - 1 ? " et " : ", ").append(l.getJSONObject(i).getString("n"));
        } catch (Exception e) { /* rien à dire */ }
        return s.toString();
    }

    static void canal(Context c) {
        NotificationChannel n = new NotificationChannel("s3_scalp", "Scalping : c'est BUY", NotificationManager.IMPORTANCE_HIGH);
        n.setSound(Uri.parse("android.resource://" + c.getPackageName() + "/" + R.raw.alerte), new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build());
        n.enableVibration(true);
        n.setVibrationPattern(new long[]{0, 200, 100, 200});
        c.getSystemService(NotificationManager.class).createNotificationChannel(n);
    }

    static List<double[]> bougies(String k, int minutes) throws Exception {
        long depuis = System.currentTimeMillis() / 1000 - 400L * minutes * 60;
        JSONObject r = new JSONObject(new String(Nouvelles.telecharger("https://api.kraken.com/0/public/OHLC?pair=" + Guet.kraken(k) + "EUR&interval=" + minutes + "&since=" + depuis), "UTF-8")).getJSONObject("result");
        List<double[]> l = new ArrayList<>();
        for (Iterator<String> it = r.keys(); it.hasNext(); ) {
            String nom = it.next();
            if ("last".equals(nom)) continue;
            JSONArray b = r.getJSONArray(nom);
            for (int i = 0; i < b.length(); i++) {
                JSONArray x = b.getJSONArray(i);
                l.add(new double[]{x.getLong(0) * 1000.0, x.getDouble(1), x.getDouble(2), x.getDouble(3), x.getDouble(4)});
            }
        }
        return l;
    }

    /** Un tour. Rend le temps à attendre avant le suivant : quelques secondes après la fin de la prochaine bougie. */
    long tour() throws Exception {
        JSONArray l = new JSONArray(pref.getString("scalp", "[]"));
        JSONObject w = new JSONObject(pref.getString("widget", "{}")), tenu = w.optJSONObject("scalp"), auto = w.optJSONObject("auto");
        long pause = 60_000;
        for (int i = 0; i < l.length(); i++) {
            JSONObject x = l.getJSONObject(i);
            String k = x.getString("k");
            int m = x.getInt("m");
            boolean virtuel = x.optBoolean("v");
            if (!k.matches("[A-Z]{2,6}") || m < 1 || m > 60) continue;
            long now = System.currentTimeMillis(), pas = m * 60_000L, finie = now / pas * pas;
            if (lu.getOrDefault(k + m, 0L) < finie && now - finie >= 3_000) {
                Trend t = Trend.lire(bougies(k, m), m, now);
                if (t.sens != 0) {
                    lu.put(k + m, finie);
                    juger(x, k, m, virtuel, t, now, w.optBoolean("silence"), !virtuel && tenu != null && k.equals(tenu.optString("k")) || x.optBoolean("tient"), !virtuel && auto != null && m == auto.optInt("m") && k.equals(auto.optString("k")));
                }
            }
            pause = Math.min(pause, lu.getOrDefault(k + m, 0L) < finie ? 5_000 : finie + pas - now + 3_500);
        }
        if (tenu != null) {  // un vrai scalp est en cours : si son stop est touché, le bot doit le savoir tout de suite
            List<double[]> b = bougies(tenu.getString("k"), 1);
            double stop = tenu.getDouble("stop");
            if (!b.isEmpty() && b.get(b.size() - 1)[4] <= stop && Double.doubleToLongBits(stop) != stopVu) {
                stopVu = Double.doubleToLongBits(stop);
                new Nouvelles(c).lancer();
                dire(tenu.getString("k"), 7300, "\uD83D\uDD34 " + tenu.getString("n") + " : la ligne est touchée", "Le stop posé chez Revolut X doit vendre tout seul. Je vérifie avec le bot, une à trois minutes.", false);
            }
            pause = Math.min(pause, 30_000);
        }
        if (rappel > 0) {
            long reste = rappel - System.currentTimeMillis();
            if (reste <= 0) {
                rappel = 0;
                new Nouvelles(c).lancer();
            } else pause = Math.min(pause, reste);
        }
        return Math.max(2_000, pause);
    }

    private void juger(JSONObject x, String k, int m, boolean virtuel, Trend t, long now, boolean silence, boolean tient, boolean auto) throws Exception {
        String cle = "scalp_vu_" + k + m;
        long vu = pref.getLong(cle, 0);
        if (t.depuis == vu) return;
        pref.edit().putLong(cle, t.depuis).apply();
        if (now - t.depuis > Math.min(2L * m, 20) * 60_000L) return;  // trop vieux pour déranger la personne
        boolean nuit = Guet.silence(silence, Calendar.getInstance().get(Calendar.HOUR_OF_DAY));
        String nom = x.getString("n") + (virtuel ? " virtuel" : "");
        if (t.sens > 0) buy(k, nom, m, t, nuit, auto && !tient);
        else if (tient) dire(k, 7200 + k.hashCode() % 90, "\uD83D\uDD34 SELL " + nom + ", " + m + " min", "SuperTrend est passé en SELL." + (virtuel ? "" : " Le bot vend, une à trois minutes."), nuit);
        if (!virtuel && (t.sens < 0 ? tient : auto && !tient)) {
            new Nouvelles(c).lancer();
            rappel = System.currentTimeMillis() + 150_000;
        }
    }

    private void buy(String k, String nom, int m, Trend t, boolean nuit, boolean auto) {
        NumberFormat f = NumberFormat.getInstance(Locale.FRANCE);
        f.setMaximumFractionDigits(1);
        dire(k, 7200 + k.hashCode() % 90, "\uD83D\uDFE2 BUY " + nom + ", " + m + " min", "SuperTrend vient de passer en BUY à " + prix(t.prix) + ". Stop vers " + prix(t.ligne) + " (−" + f.format(100 * (1 - t.ligne / t.prix)) + " %). " + (auto ? "L'Auto est allumé : le bot vérifie sur Revolut X, puis achète, une à trois minutes." : "C'est toi qui décides."), nuit);
    }

    /** Le bouton « Essayer » de la page. */
    void essayer() {
        Trend t = new Trend();
        t.prix = 100;
        t.ligne = 98;
        buy("SOL", "Solana (essai, faux signal)", 15, t, false, false);
    }

    static String prix(double x) {
        return Guet.prix(x);
    }

    private void dire(String k, int n, String titre, String texte, boolean nuit) {
        PendingIntent ouvrir = PendingIntent.getActivity(c, 7200, new Intent(Intent.ACTION_VIEW, Uri.parse("acti://ecran/Scalper"), c, Principale.class), PendingIntent.FLAG_IMMUTABLE);
        c.getSystemService(NotificationManager.class).notify("scalp", n, new Notification.Builder(c, nuit ? "s2_muet" : "s3_scalp").setSmallIcon(R.drawable.notif).setContentTitle(titre).setContentText(texte)
                .setStyle(new Notification.BigTextStyle().bigText(texte)).setLargeIcon(Nouvelles.image(c, k)).setContentIntent(ouvrir).setAutoCancel(true).setGroup("scalp-" + k).build());
    }
}
