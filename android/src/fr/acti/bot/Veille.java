package fr.acti.bot;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobParameters;
import android.app.job.JobService;
import android.content.Intent;
import android.content.SharedPreferences;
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

/** Toutes les 15 minutes environ, regarde si le bot a quelque chose à dire. */
public class Veille extends JobService {
    @Override
    public boolean onStartJob(JobParameters p) {
        new Thread(() -> {
            boolean rate = false;
            try {
                verifier();
            } catch (Exception e) {
                rate = true;
            }
            jobFinished(p, rate);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters p) {
        return true;
    }

    /** GitHub oublie parfois ses rendez-vous : si le bot dort depuis 40 minutes, on le relance. */
    private void reveiller(SharedPreferences pref, long dernier) {
        String jeton = pref.getString("jeton", null);
        long now = System.currentTimeMillis();
        if (jeton == null || dernier == 0 || now - dernier < 40 * 60_000L || now - pref.getLong("reveil", 0) < 20 * 60_000L) return;
        pref.edit().putLong("reveil", now).apply();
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
            c.getResponseCode();
            c.disconnect();
        } catch (Exception e) { /* nouvel essai au prochain contrôle */ }
    }

    private static String canal(String c) {
        return "marche".equals(c) || "bilan".equals(c) ? c : "bot";
    }

    /** Prévient une seule fois par panne quand aucun passage n'a eu lieu depuis 90 minutes. */
    private void endormi(SharedPreferences pref, NotificationManager nm, PendingIntent ouvrir, long dernier) {
        if (dernier == 0) return;
        if (System.currentTimeMillis() - dernier < 90 * 60_000L) {
            nm.cancel("panne", 1);
        } else if (pref.getLong("panne", 0) != dernier) {
            pref.edit().putLong("panne", dernier).apply();
            nm.notify("panne", 1, new Notification.Builder(this, "panne").setSmallIcon(R.drawable.notif)
                    .setContentTitle("Le bot ne tourne plus").setContentText("Aucun passage depuis plus d'une heure et demie.")
                    .setContentIntent(ouvrir).setAutoCancel(true).build());
        }
    }

    private void verifier() throws Exception {
        SharedPreferences pref = getSharedPreferences("acti", MODE_PRIVATE);
        String cle = pref.getString("cle", null);
        if (cle == null) return;  // la page n'a pas encore été ouverte
        HttpURLConnection c = (HttpURLConnection) new URL(Principale.SITE + "notif.json?" + System.currentTimeMillis()).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(15000);
        byte[] brut;
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] t = new byte[8192];
            for (int n; (n = in.read(t)) > 0 && o.size() < 500_000; ) o.write(t, 0, n);
            brut = o.toByteArray();
        } finally {
            c.disconnect();
        }
        JSONObject page = new JSONObject(new String(brut, "UTF-8"));
        long dernier = page.optLong("t", 0);
        reveiller(pref, dernier);
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("bot", "Achats, ventes et arrêts", NotificationManager.IMPORTANCE_DEFAULT));
        nm.createNotificationChannel(new NotificationChannel("marche", "Prix et fortes variations", NotificationManager.IMPORTANCE_DEFAULT));
        nm.createNotificationChannel(new NotificationChannel("bilan", "Bilans", NotificationManager.IMPORTANCE_DEFAULT));
        nm.createNotificationChannel(new NotificationChannel("panne", "Le bot ne tourne plus", NotificationManager.IMPORTANCE_DEFAULT));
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
            nm.notify(n, new Notification.Builder(this, canal(m.optString("canal"))).setSmallIcon(R.drawable.notif).setContentTitle(m.getString("titre"))
                    .setContentText(m.getString("texte")).setStyle(new Notification.BigTextStyle().bigText(m.getString("texte")))
                    .setWhen(m.getLong("t")).setShowWhen(true).setVisibility(Notification.VISIBILITY_PRIVATE)
                    .setContentIntent(ouvrir).setAutoCancel(true).build());
        }
        pref.edit().putInt("vu", Math.max(max, 0)).apply();
    }
}
