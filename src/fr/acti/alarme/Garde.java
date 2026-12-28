package fr.acti.alarme;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.math.BigDecimal;
import java.math.MathContext;
import java.text.NumberFormat;
import java.util.Calendar;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Regarde les bougies à chaque minute et prévient quand un signal naît. Ne connaît aucun compte et ne peut passer aucun ordre. */
public class Garde extends Service {
    static final int FIXE = 1;
    static final double FRAIS = .18;  // achat + vente chez Revolut X, en %
    static volatile boolean marche;
    static volatile String etat = "";
    private volatile Thread fil;
    private PowerManager.WakeLock eveil;

    static SharedPreferences pref(Context c) {
        return c.getSharedPreferences("alarme", MODE_PRIVATE);
    }

    static boolean demarrer(Context c) {
        if (!pref(c).getBoolean("allumee", false)) return true;
        if (marche) return true;
        try {
            c.startForegroundService(new Intent(c, Garde.class));
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    public static class Allumage extends BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent i) {
            demarrer(c);
        }
    }

    static void canaux(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel s = new NotificationChannel("signal", "Signaux BUY et SELL", NotificationManager.IMPORTANCE_HIGH);
        s.setSound(Uri.parse("android.resource://" + c.getPackageName() + "/raw/alerte"), new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build());
        s.enableVibration(true);
        nm.createNotificationChannel(s);
        nm.createNotificationChannel(new NotificationChannel("muet", "Signaux la nuit, sans son", NotificationManager.IMPORTANCE_LOW));
        nm.createNotificationChannel(new NotificationChannel("fixe", "Alarme allumée", NotificationManager.IMPORTANCE_MIN));
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent i, int d, int id) {
        canaux(this);
        Notification n = fixe("Je charge les bougies…");
        if (Build.VERSION.SDK_INT >= 34) startForeground(FIXE, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(FIXE, n);
        if (i != null && "arret".equals(i.getAction())) pref(this).edit().putBoolean("allumee", false).apply();
        if (!pref(this).getBoolean("allumee", false)) {
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (fil == null) {
            marche = true;
            eveil = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "alarme:garde");
            eveil.setReferenceCounted(false);
            fil = new Thread(this::boucle);
            fil.start();
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        marche = false;
        etat = "";
        Thread f = fil;
        fil = null;
        if (f != null) f.interrupt();
        if (eveil != null && eveil.isHeld()) eveil.release();
        super.onDestroy();
    }

    private Notification fixe(String texte) {
        PendingIntent ouvrir = PendingIntent.getActivity(this, 0, new Intent(this, Ecran.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent arret = PendingIntent.getForegroundService(this, 1, new Intent(this, Garde.class).setAction("arret"), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, "fixe").setSmallIcon(R.drawable.notif).setContentTitle("Alarme allumée").setContentText(texte).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
                .setContentIntent(ouvrir).addAction(new Notification.Action.Builder(null, "Éteindre", arret).build()).build();
    }

    static String nombre(double x, int chiffres) {
        NumberFormat f = NumberFormat.getInstance(Locale.FRANCE);
        f.setMinimumFractionDigits(chiffres);
        f.setMaximumFractionDigits(chiffres);
        return f.format(x);
    }

    /** Six chiffres utiles, même pour les cryptos à 0,00001 $. */
    static String prix(double x) {
        return new BigDecimal(x).round(new MathContext(6)).stripTrailingZeros().toPlainString().replace('.', ',') + " $";
    }

    static String pour(double x) {
        return (x < 0 ? "−" : "+") + nombre(Math.abs(x), 2) + " %";
    }

    private void boucle() {
        SharedPreferences p = pref(this);
        NotificationManager nm = getSystemService(NotificationManager.class);
        Map<String, Marche> tout = new HashMap<>();
        String affiche = "";
        long minute = 0;
        while (marche && Thread.currentThread() == fil) {
            long now = System.currentTimeMillis();
            boolean charge = minute == 0;
            minute = now / 60_000;
            eveil.acquire(10 * 60_000L);
            int vus = 0, rates = 0;
            for (String[] c : Marche.CRYPTOS) {
                if (!marche || Thread.currentThread() != fil) return;
                if (!p.getBoolean("c_" + c[0], true)) continue;
                try {
                    Marche heures = tout.computeIfAbsent(c[0] + 60, k -> new Marche(c[0], 60));
                    heures(heures);
                    boolean ok = !heures.inconnue;
                    for (int m : new int[]{1, 5, 15}) {
                        if (!ok || !p.getBoolean("m_" + m, true)) continue;
                        Marche b = tout.computeIfAbsent(c[0] + m, k -> new Marche(c[0], m));
                        if (!enRetard(b)) continue;
                        int n = b.avancer(System.currentTimeMillis());
                        for (int e = 0; n == 0 && e < 3; e++) {  // la bougie finie n'est pas encore publiée
                            Thread.sleep(700);
                            n = b.avancer(System.currentTimeMillis());
                        }
                        if (n == 0) continue;
                        juger(p, c[0], m, b);
                        Signal s = Signal.dernier(b.finies, heures.finies);
                        if (s != null && System.currentTimeMillis() - s.t - b.pas < 90_000 && p.getBoolean(s.sens < 0 ? "sell" : "buy", s.sens < 0)) {
                            noter(p, c, m, s);
                            prevenir(this, c, m, s.sens, s.entree, s.stop, s.but, s.ratio, p.getBoolean("nuit", true));
                        }
                    }
                    if (ok) vus++;
                } catch (InterruptedException e) {
                    return;
                } catch (Exception e) {
                    rates++;
                }
                if (charge) nm.notify(FIXE, fixe(etat = "Je charge les bougies : " + vus + " cryptos prêtes"));
            }
            etat = vus == 0 ? (rates > 0 ? "Pas de connexion. Je réessaie." : "Aucune crypto choisie.") : "Je surveille " + vus + " cryptos" + (rates > 0 ? " (" + rates + " sans réponse)" : "");
            if (!etat.equals(affiche)) nm.notify(FIXE, fixe(etat));
            affiche = etat;
            sendBroadcast(new Intent("fr.acti.alarme.MAJ").setPackage(getPackageName()));
            try {
                Thread.sleep(Math.max(500, 60_000 - System.currentTimeMillis() % 60_000 + 1200));
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    private static boolean enRetard(Marche b) {
        return b.finies.isEmpty() || System.currentTimeMillis() - b.finies.get(b.finies.size() - 1)[0] >= 2 * b.pas;
    }

    private static void heures(Marche h) throws Exception {
        if (!h.inconnue && enRetard(h)) h.avancer(System.currentTimeMillis());
    }

    /** Garde le signal pour dire plus tard s'il a touché le but ou le stop. */
    private static synchronized void noter(SharedPreferences p, String[] c, int m, Signal s) throws Exception {
        JSONArray a = new JSONArray(p.getString("signaux", "[]")), r = new JSONArray();
        r.put(new JSONObject().put("c", c[0]).put("n", c[1]).put("m", m).put("t", s.t + m * 60_000L).put("s", s.sens).put("e", s.entree).put("stop", s.stop).put("but", s.but).put("r", 0));
        for (int i = 0; i < Math.min(a.length(), 149); i++) r.put(a.get(i));
        p.edit().putString("signaux", r.toString()).apply();
    }

    /** Le but ou le stop a-t-il été touché ? Si la même bougie touche les deux, on compte perdu. */
    private static synchronized void juger(SharedPreferences p, String c, int m, Marche b) throws Exception {
        JSONArray a = new JSONArray(p.getString("signaux", "[]"));
        int g = p.getInt("gagnes", 0), d = p.getInt("perdus", 0);
        boolean change = false;
        for (int i = 0; i < a.length(); i++) {
            JSONObject x = a.getJSONObject(i);
            if (x.getInt("r") != 0 || x.getInt("m") != m || !c.equals(x.getString("c"))) continue;
            int s = x.getInt("s");
            for (double[] z : b.finies) {
                if (z[0] < x.getLong("t")) continue;
                boolean stop = s > 0 ? z[3] <= x.getDouble("stop") : z[2] >= x.getDouble("stop"), but = s > 0 ? z[2] >= x.getDouble("but") : z[3] <= x.getDouble("but");
                if (!stop && !but) continue;
                x.put("r", stop ? -1 : 1);
                if (stop) d++;
                else g++;
                change = true;
                break;
            }
        }
        if (change) p.edit().putString("signaux", a.toString()).putInt("gagnes", g).putInt("perdus", d).apply();
    }

    static void prevenir(Context c, String[] crypto, int m, int sens, double entree, double stop, double but, double ratio, boolean calme) {
        int h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY);
        boolean nuit = calme && (h >= 22 || h < 8);
        double perte = 100 * Math.abs(entree - stop) / entree, gain = 100 * Math.abs(but - entree) / entree;
        String court = "Stop " + prix(stop) + "   But " + prix(but);
        String texte = "Prix : " + prix(entree) + "\nStop (SL) : " + prix(stop) + "\nBut (TP) : " + prix(but) + "\nGain : " + nombre(ratio, 1) + " fois la perte"
                + "\nAvec " + nombre(FRAIS, 2) + " % de frais : " + pour(gain - FRAIS) + " si gagné, " + pour(-perte - FRAIS) + " si perdu";
        Intent voir = new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.tradingview.com/chart/?symbol=BINANCE%3A" + crypto[0] + "USDT&interval=" + m)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        int n = (crypto[0] + m).hashCode();
        c.getSystemService(NotificationManager.class).notify("s", n, new Notification.Builder(c, nuit ? "muet" : "signal").setSmallIcon(R.drawable.notif).setColor(sens < 0 ? 0xFFD63A46 : 0xFF0B8F6A)
                .setContentTitle((sens < 0 ? "🔴 SELL " : "🟢 BUY ") + crypto[1] + ", " + m + " min").setContentText(court).setStyle(new Notification.BigTextStyle().bigText(texte)).setGroup(crypto[0] + m)
                .setContentIntent(PendingIntent.getActivity(c, n, voir, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT)).setAutoCancel(true).setTimeoutAfter(Math.max(10, 4 * m) * 60_000L).build());
    }
}
