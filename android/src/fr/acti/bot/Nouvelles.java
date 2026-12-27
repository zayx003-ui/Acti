package fr.acti.bot;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.media.AudioAttributes;
import android.net.Uri;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** Ce que le bot a à dire : télécharge, déchiffre, affiche. Sert à la veille (toutes les 15 minutes) et au suivi en direct. */
class Nouvelles extends ContextWrapper {
    Nouvelles(Context c) {
        super(c);
    }

    /** GitHub oublie parfois ses rendez-vous : si le bot dort depuis 40 minutes, on le relance. */
    private void reveiller(SharedPreferences pref, long dernier) {
        long now = System.currentTimeMillis();
        if (dernier != 0 && now - dernier >= 40 * 60_000L && now - pref.getLong("reveil", 0) >= 20 * 60_000L) lancer();
    }

    /** Lance un passage du bot. Faux s'il n'y a pas de code GitHub, ou si ça n'a pas marché. */
    boolean lancer() {
        SharedPreferences pref = getSharedPreferences("acti", MODE_PRIVATE);
        String jeton = pref.getString("jeton", null);
        if (jeton == null) return false;
        pref.edit().putLong("reveil", System.currentTimeMillis()).apply();
        try {
            HttpURLConnection c = (HttpURLConnection) new URL(
                    "https://api.github.com/repos/zayx003-ui/Acti/actions/workflows/bot.yml/dispatches").openConnection();
            c.setRequestMethod("POST");
            c.setConnectTimeout(15000);
            c.setReadTimeout(15000);
            c.setDoOutput(true);
            c.setRequestProperty("Authorization", "Bearer " + jeton);
            c.setRequestProperty("Accept", "application/vnd.github+json");
            c.getOutputStream().write("{\"ref\":\"main\"}".getBytes("UTF-8"));
            int code = c.getResponseCode();
            c.disconnect();
            return code >= 200 && code < 300;
        } catch (Exception e) {
            return false;  // nouvel essai au prochain contrôle
        }
    }

    /** Un son et une vibration par sorte d'événement. Android fige un canal une fois créé, d'où le numéro. */
    private void canal(NotificationManager nm, String id, String nom, int son, long[] vibre) {
        NotificationChannel c = new NotificationChannel("s2_" + id, nom, NotificationManager.IMPORTANCE_DEFAULT);
        c.setSound(Uri.parse("android.resource://" + getPackageName() + "/" + son), new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
        c.enableVibration(true);
        c.setVibrationPattern(vibre);
        nm.createNotificationChannel(c);
    }

    void canaux(NotificationManager nm) {
        for (String v : new String[]{"bot", "marche", "bilan"}) nm.deleteNotificationChannel(v);
        canal(nm, "achat", "Achats", R.raw.achat, new long[]{0, 60, 60, 60});
        canal(nm, "gain", "Ventes gagnantes", R.raw.gain, new long[]{0, 40, 50, 40, 50, 120});
        canal(nm, "perte", "Ventes perdantes", R.raw.perte, new long[]{0, 450});
        canal(nm, "alerte", "Alertes de prix", R.raw.alerte, new long[]{0, 90, 70, 90});
        canal(nm, "bilan", "Bilans et infos", R.raw.bilan, new long[]{0, 50});
        canal(nm, "urgent", "Urgences", R.raw.urgent, new long[]{0, 250, 120, 250, 120, 250});
        NotificationChannel f = new NotificationChannel("suivi", "Suivi en direct (toujours affiché)", NotificationManager.IMPORTANCE_LOW);
        f.setShowBadge(false);
        nm.createNotificationChannel(f);
        NotificationChannel m = new NotificationChannel("s2_muet", "La nuit, sans bruit", NotificationManager.IMPORTANCE_LOW);
        nm.createNotificationChannel(m);
        nm.createNotificationChannel(new NotificationChannel("panne", "Le bot ne tourne plus", NotificationManager.IMPORTANCE_DEFAULT));
    }

    /** Logo d'une crypto, préparé à la construction de l'appli (dossier logos/). 0 : pas de logo. */
    static int logo(Context c, String k) {
        return k == null || !k.matches("[A-Z0-9]{2,10}") ? 0 : c.getResources().getIdentifier("lg_" + k.toLowerCase(java.util.Locale.ROOT), "drawable", c.getPackageName());
    }

    static android.graphics.drawable.Icon image(Context c, String k) {
        int n = logo(c, k);
        return n == 0 ? null : android.graphics.drawable.Icon.createWithResource(c, n);
    }

    private static String choix(JSONObject m) {
        if (m.optBoolean("urgent")) return "s2_urgent";
        if (m.optBoolean("muet")) return "s2_muet";
        String g = m.optString("genre");
        return "achat".equals(g) || "gain".equals(g) || "perte".equals(g) || "alerte".equals(g) ? "s2_" + g : "s2_bilan";
    }

    /** Petite image : la courbe des 48 dernières heures, et le message en entier dessous. */
    private Bitmap image(JSONArray c, String texte) throws Exception {
        int L = 900, H = 450, bas = 250;
        Bitmap b = Bitmap.createBitmap(L, H, Bitmap.Config.ARGB_8888);
        Canvas x = new Canvas(b);
        x.drawColor(Color.parseColor("#000000"));
        double mi = Double.MAX_VALUE, ma = -Double.MAX_VALUE;
        for (int i = 0; i < c.length(); i++) {
            mi = Math.min(mi, c.getDouble(i));
            ma = Math.max(ma, c.getDouble(i));
        }
        Path p = new Path();
        float X = 0, Y = 0;
        for (int i = 0; i < c.length(); i++) {
            X = 36 + i * (L - 72f) / (c.length() - 1);
            Y = (float) (bas - (c.getDouble(i) - mi) / Math.max(ma - mi, 1e-12) * (bas - 50));
            if (i == 0) p.moveTo(X, Y);
            else p.lineTo(X, Y);
        }
        Paint q = new Paint(Paint.ANTI_ALIAS_FLAG);
        q.setStyle(Paint.Style.STROKE);
        q.setStrokeWidth(8);
        q.setStrokeJoin(Paint.Join.ROUND);
        q.setColor(Color.parseColor(c.getDouble(c.length() - 1) >= c.getDouble(0) ? "#3ddc84" : "#ff6b6b"));
        x.drawPath(p, q);
        q.setStyle(Paint.Style.FILL);
        x.drawCircle(X, Y, 13, q);
        TextPaint t = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        t.setColor(Color.parseColor("#ffffff"));
        t.setTextSize(36);
        x.translate(36, bas + 32);
        StaticLayout.Builder.obtain(texte, 0, texte.length(), t, L - 72).setMaxLines(4).build().draw(x);
        return b;
    }

    /** Données du widget, chiffrées avec la même clé que les notifications. */
    private void widget(SharedPreferences pref, JSONObject page, String cle, long t) {
        try {
            byte[] d = Base64.decode(page.getString("w"), Base64.DEFAULT);
            Cipher x = Cipher.getInstance("AES/GCM/NoPadding");
            x.init(Cipher.DECRYPT_MODE, new SecretKeySpec(Base64.decode(cle, Base64.DEFAULT), "AES"), new GCMParameterSpec(128, d, 0, 12));
            pref.edit().putString("widget", new String(x.doFinal(d, 12, d.length - 12), "UTF-8")).putLong("widget_t", t).apply();
        } catch (Exception e) { /* page plus ancienne : rien à montrer */ }
        WidgetSolde.dessiner(this);
    }

    /** Prévient une seule fois par panne quand aucun passage n'a eu lieu depuis 90 minutes. */
    private void endormi(SharedPreferences pref, NotificationManager nm, PendingIntent ouvrir, long dernier) {
        if (dernier == 0) return;
        if (System.currentTimeMillis() - dernier < 90 * 60_000L) {
            nm.cancel("panne", 1);
        } else if (pref.getLong("panne", 0) != dernier) {
            pref.edit().putLong("panne", dernier).apply();
            nm.notify("panne", 1, new Notification.Builder(this, "panne").setSmallIcon(R.drawable.notif)
                    .setContentTitle("😴 Le bot s'est endormi").setContentText("Ouvre ACTI et touche « Vérifier maintenant ».")
                    .setContentIntent(ouvrir).setAutoCancel(true).build());
        }
    }

    /** Télécharge les nouvelles du bot et montre celles qu'on n'a pas encore vues. Un seul à la fois : la veille et le suivi en direct l'appellent. */
    void verifier() throws Exception {
        synchronized (Nouvelles.class) {
            verifier1();
        }
    }

    static byte[] telecharger(String adresse) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(adresse).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(15000);
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] t = new byte[8192];
            for (int n; (n = in.read(t)) > 0 && o.size() < 500_000; ) o.write(t, 0, n);
            return o.toByteArray();
        } finally {
            c.disconnect();
        }
    }

    private void verifier1() throws Exception {
        SharedPreferences pref = getSharedPreferences("acti", MODE_PRIVATE);
        String cle = pref.getString("cle", null);
        if (cle == null) return;  // la page n'a pas encore été ouverte
        byte[] brut = telecharger(Principale.SITE + "notif.json?" + System.currentTimeMillis());
        JSONObject page = new JSONObject(new String(brut, "UTF-8"));
        long dernier = page.optLong("t", 0);
        reveiller(pref, dernier);
        NotificationManager nm = getSystemService(NotificationManager.class);
        canaux(nm);
        widget(pref, page, cle, dernier);
        PendingIntent ouvrir = PendingIntent.getActivity(this, 0, new Intent(this, Principale.class), PendingIntent.FLAG_IMMUTABLE);
        endormi(pref, nm, ouvrir, dernier);
        byte[] d = Base64.decode(page.getString("d"), Base64.DEFAULT);
        Cipher x = Cipher.getInstance("AES/GCM/NoPadding");
        x.init(Cipher.DECRYPT_MODE, new SecretKeySpec(Base64.decode(cle, Base64.DEFAULT), "AES"), new GCMParameterSpec(128, d, 0, 12));
        JSONArray l = new JSONArray(new String(x.doFinal(d, 12, d.length - 12), "UTF-8"));
        int vu = pref.getInt("vu", -1), max = vu;
        for (int i = 0; i < l.length(); i++) {
            JSONObject m = l.getJSONObject(i);
            int n = m.getInt("n");
            max = Math.max(max, n);
            if (vu < 0 || n <= vu) continue;  // au premier lancement, on ne rejoue pas le passé
            String texte = m.getString("texte");
            JSONArray c2 = m.optJSONArray("courbe");
            Notification.Style style = new Notification.BigTextStyle().bigText(texte);
            if (c2 != null && c2.length() > 4) {
                try {
                    style = new Notification.BigPictureStyle().bigPicture(image(c2, texte));
                } catch (Exception e) { /* le texte suffit */ }
            }
            nm.notify(n, new Notification.Builder(this, choix(m)).setSmallIcon(R.drawable.notif).setContentTitle(m.getString("titre")).setLargeIcon(image(this, m.isNull("k") ? null : m.optString("k")))
                    .setGroup(m.isNull("k") ? "acti" : "crypto-" + m.optString("k"))
                    .setContentText(texte).setStyle(style)
                    .setWhen(m.getLong("t")).setShowWhen(true).setVisibility(Notification.VISIBILITY_PRIVATE)
                    .setContentIntent(ouvrir).setAutoCancel(true).build());
        }
        pref.edit().putInt("vu", Math.max(max, 0)).apply();
    }
}
