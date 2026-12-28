package fr.acti.bot;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.os.BatteryManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.NumberFormat;
import java.util.Calendar;
import java.util.Locale;

/**
 * Suivi en direct, si la personne l'a demandé. Sert aussi à prévenir quand SuperTrend passe en BUY (voir Scalpeur). Regarde le prix chez Kraken (public, sans compte), et le compare aux ordres que la grille a laissés
 * chez Revolut X. Dès qu'un ordre est touché : une notification tout de suite, puis un passage du bot, qui confirme avec le vrai résultat.
 * Il ne connaît aucune clé Revolut X : il ne peut ni acheter, ni vendre.
 * Écran éteint et sur batterie, le téléphone dort entre deux regards : une alarme le réveille. Il reste éveillé s'il charge,
 * si un vrai scalp est en cours, ou si un ordre vient d'être touché (voir `vigilant` et `dormir`).
 */
public class Suivi extends Service {
    static final int FIXE = 7001, TOUCHE = 7100;
    private static final int GRILLE = 0, SCALP = 1;
    private static volatile boolean marche;
    private static volatile Suivi moi;
    private volatile Thread fil, fil2;
    private PowerManager.WakeLock eveil;
    private volatile Notification derniere;  // la dernière montrée
    private final Object sommeil = new Object();
    private final boolean[] eveille = {true, true}, secoue = new boolean[2];  // un par fil : a besoin du téléphone éveillé ; doit regarder tout de suite
    private final long[] prochain = new long[2], regard = new long[2];
    private BroadcastReceiver ecran;

    static boolean voulu(Context c) {
        return c.getSharedPreferences("acti", MODE_PRIVATE).getBoolean("direct", false);
    }

    /** Le service sert à deux choses : les ordres de la grille, et les signaux du scalping. */
    static boolean utile(Context c) {
        return voulu(c) || Scalpeur.voulu(c);
    }

    /** Un des deux vient d'être éteint : le service s'arrête s'il ne sert plus, ou change seulement de texte. */
    static void reveiller(Context c) {
        if (!marche) return;
        if (!utile(c)) c.stopService(new Intent(c, Suivi.class));
        else try {
            c.startForegroundService(new Intent(c, Suivi.class));
        } catch (RuntimeException e) { /* il tourne déjà */ }
    }

    /** Ne fait rien si le suivi n'est pas demandé ou s'il tourne déjà. Android peut refuser quand l'appli est fermée : on réessaiera. */
    static void demarrer(Context c) {
        if (!utile(c) || marche) return;
        try {
            c.startForegroundService(new Intent(c, Suivi.class));
        } catch (RuntimeException e) { /* prochain essai dans 15 minutes, ou à l'ouverture de l'appli */ }
    }

    /** L'alarme du prochain regard. Si Android ou Xiaomi avait coupé le service, elle le relance. */
    public static class Reveil extends BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent i) {
            Suivi s = moi;
            if (s != null && marche) s.sonner();
            else demarrer(c);
        }
    }

    static boolean eco(Context c) {
        return c.getSharedPreferences("acti", MODE_PRIVATE).getBoolean("eco", true);
    }

    /** Le réglage vient de changer : on regarde tout de suite, avec le nouveau rythme. */
    static void secouer() {
        Suivi s = moi;
        if (s != null) s.regarder(0);
    }

    /** Au démarrage du téléphone et après une mise à jour de l'appli. */
    public static class Allumage extends BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent i) {
            demarrer(c);
        }
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent i, int drapeaux, int id) {
        new Nouvelles(this).canaux(getSystemService(NotificationManager.class));
        Scalpeur.canal(this);
        Notification n = derniere != null ? derniere : fixe("Suivi en direct", "Je regarde les prix…", "Je regarde les prix…");
        if (Build.VERSION.SDK_INT >= 34) startForeground(FIXE, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(FIXE, n);
        if (i != null && "essai".equals(i.getAction())) new Scalpeur(this).essayer();
        if (i != null && "arret".equals(i.getAction())) getSharedPreferences("acti", MODE_PRIVATE).edit().putBoolean("direct", false).putString("scalp", "").apply();
        if (!utile(this)) {
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (fil == null) {
            marche = true;
            moi = this;
            eveil = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "acti:suivi");
            eveil.setReferenceCounted(false);
            eveil.acquire(10 * 60_000L);
            ecran = new BroadcastReceiver() {
                @Override
                public void onReceive(Context c, Intent e) {
                    regarder(30_000);  // la personne regarde son téléphone : prix frais
                }
            };
            registerReceiver(ecran, new IntentFilter(Intent.ACTION_SCREEN_ON));
            fil = new Thread(this::boucle);
            fil.start();
            fil2 = new Thread(this::scalper);
            fil2.start();
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        marche = false;
        moi = null;
        if (ecran != null) unregisterReceiver(ecran);
        ecran = null;
        getSystemService(AlarmManager.class).cancel(reveil());
        for (Thread f : new Thread[]{fil, fil2}) if (f != null) f.interrupt();
        fil = fil2 = null;
        if (eveil != null && eveil.isHeld()) eveil.release();
        super.onDestroy();
    }

    // ------------------------------------------------------------------ sommeil du téléphone
    private PendingIntent reveil() {
        return PendingIntent.getBroadcast(this, 91, new Intent(this, Reveil.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private boolean allume() {
        return getSystemService(PowerManager.class).isInteractive();
    }

    /** Vrai : le téléphone reste éveillé comme avant. Il charge, un vrai scalp est en cours, ou la personne ne veut pas de l'économie. */
    private boolean vigilant() {
        if (!eco(this)) return true;
        Intent b = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (b != null && b.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0) return true;
        try {
            return new JSONObject(getSharedPreferences("acti", MODE_PRIVATE).getString("widget", "{}")).optJSONObject("scalp") != null;
        } catch (org.json.JSONException e) {
            return false;
        }
    }

    /** Attend le prochain regard. Si les deux fils dorment, le téléphone peut dormir aussi : une alarme le réveillera à l'heure. */
    private void dormir(int qui, long pause, boolean vigilant) throws InterruptedException {
        long fin = System.currentTimeMillis() + pause;
        synchronized (sommeil) {
            if ((qui == GRILLE ? fil : fil2) != Thread.currentThread()) throw new InterruptedException();  // service arrêté entre-temps
            prochain[qui] = fin;
            eveille[qui] = vigilant || pause < 30_000;
            while (marche && !secoue[qui]) {
                long reste = fin - System.currentTimeMillis();
                if (reste <= 0) break;
                if (eveille[GRILLE] || eveille[SCALP]) eveil.acquire(10 * 60_000L);
                else {
                    programmer(Math.min(prochain[GRILLE], prochain[SCALP]));
                    if (eveil.isHeld()) eveil.release();
                }
                sommeil.wait(reste);
            }
            if (!marche) throw new InterruptedException();
            secoue[qui] = false;
            eveille[qui] = true;
            regard[qui] = System.currentTimeMillis();
            eveil.acquire(10 * 60_000L);
        }
        Log.i("ActiSuivi", qui == GRILLE ? "regard grille" : "regard scalp");
    }

    private void programmer(long t) {
        AlarmManager a = getSystemService(AlarmManager.class);
        try {
            if (Build.VERSION.SDK_INT < 31 || a.canScheduleExactAlarms()) a.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, reveil());
            else a.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, reveil());
        } catch (RuntimeException e) {
            a.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, reveil());
        }
    }

    /** L'alarme sonne : le téléphone reste éveillé le temps que les fils regardent. Ils le rendormiront. */
    private void sonner() {
        synchronized (sommeil) {
            eveil.acquire(60_000L);
            sommeil.notifyAll();
        }
    }

    /** Réveille les fils qui n'ont pas regardé depuis `age` millisecondes. */
    private void regarder(long age) {
        long now = System.currentTimeMillis();
        synchronized (sommeil) {
            for (int i = 0; i < 2; i++) if (now - regard[i] >= age) secoue[i] = true;
            sommeil.notifyAll();
        }
    }

    // ------------------------------------------------------------------ notifications et regards
    private Notification fixe(String titre, String court, String texte) {
        return fixe(titre, court, texte, null);
    }

    /** `court` se voit toujours. Quand on déplie : une ligne par crypto (`lignes`), avec son logo, ou `texte`. */
    private Notification fixe(String titre, String court, String texte, java.util.List<String[]> lignes) {
        PendingIntent ouvrir = PendingIntent.getActivity(this, 0, new Intent(this, Principale.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent arret = PendingIntent.getForegroundService(this, 1, new Intent(this, Suivi.class).setAction("arret"), PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = new Notification.Builder(this, "suivi").setSmallIcon(R.drawable.notif).setContentTitle(titre).setContentText(court)
                .setStyle(new Notification.BigTextStyle().bigText(texte)).setOngoing(true).setGroup("suivi").setOnlyAlertOnce(true).setShowWhen(false).setContentIntent(ouvrir)
                .addAction(new Notification.Action.Builder(null, "Arrêter le suivi", arret).build());
        if (lignes != null && !lignes.isEmpty()) {
            RemoteViews grand = new RemoteViews(getPackageName(), R.layout.notif_grand);
            grand.setTextViewText(R.id.titre, titre);
            for (String[] l : lignes) {
                RemoteViews v = new RemoteViews(getPackageName(), R.layout.notif_ligne);
                int logo = Nouvelles.logo(this, l[0]);
                if (logo != 0) v.setImageViewResource(R.id.logo, logo);
                else v.setViewVisibility(R.id.logo, View.INVISIBLE);
                v.setTextViewText(R.id.nom, l[1]);
                v.setTextViewText(R.id.ordres, l[2]);
                if (l[3].isEmpty() || lignes.size() > 3) v.setViewVisibility(R.id.temps, View.GONE);  // la place est comptée
                else v.setTextViewText(R.id.temps, l[3]);
                grand.addView(R.id.lignes, v);
            }
            b.setStyle(new Notification.DecoratedCustomViewStyle()).setCustomBigContentView(grand);
        }
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        return b.build();
    }

    private static String nombre(double x, int chiffres) {
        NumberFormat f = NumberFormat.getInstance(Locale.FRANCE);
        f.setMaximumFractionDigits(chiffres);
        f.setMinimumFractionDigits(chiffres);
        return f.format(x);
    }

    private static String prix(double x) {
        return Guet.prix(x);
    }

    /** +1,2 % ou −0,4 %. */
    private static String pour(double x) {
        return (Math.abs(x) < 0.05 ? "" : x < 0 ? "−" : "+") + nombre(Math.abs(x), 1) + " %";
    }

    /** Les signaux SuperTrend, à part : une panne ici ne gêne pas le suivi de la grille. */
    private void scalper() {
        Scalpeur s = new Scalpeur(this);
        int rates = 0;
        while (marche && Thread.currentThread() == fil2) {
            boolean allume = allume(), vif = vigilant();
            long pause = allume ? 20_000 : 30 * 60_000L;
            if (WidgetGrand.regarde(this)) WidgetGrand.rafraichir(this, false);  // le grand widget profite du suivi
            if (Scalpeur.voulu(this)) {
                try {
                    pause = s.tour();
                    if (allume) pause = Math.min(pause, 20_000);  // on regarde souvent si la personne a changé de crypto
                    rates = 0;
                } catch (Exception e) {
                    pause = Math.min(allume || vif ? 60_000L : 600_000L, 5_000L << Math.min(7, rates++));  // pas de réseau de la nuit : de moins en moins souvent
                }
            }
            try {
                dormir(SCALP, pause, vif);
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    private void boucle() {
        Nouvelles nouvelles = new Nouvelles(this);
        SharedPreferences pref = getSharedPreferences("acti", MODE_PRIVATE);
        NotificationManager nm = getSystemService(NotificationManager.class);
        long lu = 0, attente = 0, avant = 0;  // dernière lecture du bot ; heure du réveil demandé ; passage connu à ce moment-là
        int rates = 0;
        String affiche = "";
        while (marche && Thread.currentThread() == fil) {
            long pause = 60_000, now = System.currentTimeMillis();
            boolean vif = vigilant(), dort = !vif && !allume();
            try {
                if (now - lu >= (attente > 0 ? 15_000 : dort ? 570_000 : 300_000)) {
                    lu = now;
                    try {
                        nouvelles.verifier();
                    } catch (Exception e) { /* pas de réseau : la suite le dira aussi */ }
                }
                String brut = pref.getString("widget", null);
                JSONObject w = brut == null ? new JSONObject() : new JSONObject(brut);
                JSONArray guet = w.optJSONArray("guet");
                long passage = pref.getLong("widget_t", 0);
                JSONObject touches = new JSONObject(pref.getString("touches", "{}"));
                if (attente > 0 && (passage > avant || now - attente > 8 * 60_000L)) {
                    conclure(nm, touches, guet, passage > avant);
                    pref.edit().putString("touches", touches.toString()).apply();
                    attente = 0;
                }
                String texte, court, titre = "Suivi en direct";
                java.util.ArrayList<String[]> lignes = new java.util.ArrayList<>();
                if (!voulu(this)) {
                    titre = "Scalping surveillé";
                    texte = court = "Je te préviens quand SuperTrend passe en BUY : " + Scalpeur.noms(this) + ".";
                    pause = dort ? Guet.pauseEco(System.currentTimeMillis()) : 20_000;
                } else if (guet == null || guet.length() == 0) {
                    texte = court = "La grille n'a pas d'ordre en attente.";
                    pause = attente > 0 ? 15_000 : dort ? Guet.pauseEco(System.currentTimeMillis()) : 300_000;
                } else {
                    StringBuilder noms = new StringBuilder(), phrase = new StringBuilder(), resume = new StringBuilder();
                    for (int i = 0; i < guet.length(); i++) noms.append(i == 0 ? "" : ",").append(Guet.kraken(guet.getJSONObject(i).getString("k"))).append("EUR");
                    JSONObject r = new JSONObject(new String(Nouvelles.telecharger("https://api.kraken.com/0/public/Ticker?pair=" + noms), "UTF-8")).getJSONObject("result");
                    double proche = 99, tenu = 0, euros = w.optDouble("reste", 0);
                    boolean complet = w.has("somme");
                    boolean nouveau = false;
                    for (int i = 0; i < guet.length(); i++) {
                        JSONObject g = guet.getJSONObject(i);
                        String k = g.getString("k"), nom = g.optString("n", k), x = Guet.kraken(k);
                        JSONObject t = r.optJSONObject("X" + x + "ZEUR") != null ? r.getJSONObject("X" + x + "ZEUR") : r.optJSONObject(x + "EUR");
                        if (t == null) {
                            complet = false;
                            continue;
                        }
                        double bid = t.getJSONArray("b").getDouble(0), ask = t.getJSONArray("a").getDouble(0), milieu = (bid + ask) / 2, dv = 99, da = 99;
                        JSONArray ordres = g.getJSONArray("o");
                        for (int j = 0; j < ordres.length(); j++) {
                            String sens = ordres.getJSONArray(j).getString(0);
                            boolean vente = "v".equals(sens), limite = "s".equals(sens);  // s : limite de perte, sous laquelle le bot doit tout vendre
                            double p = ordres.getJSONArray(j).getDouble(1);
                            if (vente) dv = Math.min(dv, Guet.distance(true, p, milieu));
                            else if (!limite) da = Math.min(da, Guet.distance(false, p, milieu));
                            String id = k + sens + p;
                            JSONObject d = touches.optJSONObject(id);
                            int deja = d == null ? 0 : d.optInt("n");
                            if (d != null && now - d.optLong("t") < 30 * 60_000L || !Guet.touche(vente, p, bid, ask, deja)) continue;
                            touches.put(id, new JSONObject().put("t", now).put("n", deja + 1).put("nom", nom).put("k", k).put("vente", vente).put("p", p));
                            prevenir(nm, w.optBoolean("silence") && !limite, k, nom, vente, limite, p, pref.getString("jeton", null) != null);
                            nouveau = true;
                        }
                        proche = Math.min(proche, Math.min(dv, da));
                        tenu += g.optDouble("q", 0) * bid;
                        euros += g.optDouble("e", 0);
                        complet &= g.has("q");
                        String ou = g.has("d") ? pour(100 * (milieu / g.getDouble("d") - 1)) : "";
                        resume.append(i == 0 ? "" : "  ").append(Guet.pastille(k)).append(" ").append(k).append(" ").append(ou.isEmpty() ? prix(milieu) : ou);
                        double haut = dv < 99 ? milieu * (1 + dv / 100) : g.optDouble("h", 0), bas = da < 99 ? milieu * (1 - da / 100) : g.optDouble("b", 0);
                        double h = Guet.heures(.5, milieu, bas, haut, g.optDouble("s", 0));
                        String ordresTxt = (dv < 99 ? "💰 vend à +" + nombre(dv, 1) + " %" : "💰 tout est vendu") + (da < 99 ? "   🛒 achète à −" + nombre(da, 1) + " %" : "");
                        String temps = h < 0 ? "" : "⏱️ 1 chance sur 2 d'ici " + Guet.duree(h);
                        lignes.add(new String[]{k, nom + "  " + prix(milieu) + (ou.isEmpty() ? "" : "  (" + ou + ")"), ordresTxt, temps});
                        phrase.append(i == 0 ? "" : "\n").append(nom).append(" ").append(ou.isEmpty() ? "" : ou + ", ").append(prix(milieu)).append(" : ").append(dv < 99 ? "vend à +" + nombre(dv, 1) + " %" : "tout est vendu")
                                .append(da < 99 ? ", achète à −" + nombre(da, 1) + " %" : "");
                    }
                    if (nouveau) {
                        pref.edit().putString("touches", touches.toString()).apply();
                        if (attente == 0 && nouvelles.lancer()) {
                            attente = now;
                            avant = passage;
                        }
                    }
                    texte = phrase.toString();
                    court = resume.toString();
                    if (complet) {
                        double gain = Guet.gain(euros, tenu, w.optDouble("frais", 0), w.getDouble("somme"));
                        titre = (gain < -0.05 ? "📉" : gain > 0.05 ? "📈" : "⚖️") + " Ta grille : " + pour(gain);
                    }
                    pause = attente > 0 ? 15_000 : dort ? Guet.pauseEco(System.currentTimeMillis()) : Guet.pause(proche);
                }
                rates = 0;
                StringBuilder tout = new StringBuilder(titre + texte);
                for (String[] l : lignes) tout.append(l[1]).append(l[2]).append(l[3]);
                if (!tout.toString().equals(affiche)) nm.notify(FIXE, derniere = fixe(titre, court, texte, lignes));
                affiche = tout.toString();
            } catch (Exception e) {
                pause = Math.min(300_000L, 30_000L << Math.min(4, rates++));
                if (rates == 3) nm.notify(FIXE, fixe("Suivi en direct", "Pas de connexion. Je réessaie.", "Pas de connexion. Je réessaie."));
                if (rates >= 3) affiche = "";
            }
            try {
                dormir(GRILLE, pause, vif || attente > 0);
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    private void prevenir(NotificationManager nm, boolean silence, String k, String nom, boolean vente, boolean limite, double p, boolean verifie) {
        PendingIntent ouvrir = PendingIntent.getActivity(this, 0, new Intent(this, Principale.class), PendingIntent.FLAG_IMMUTABLE);
        String texte = (limite ? "Limite de perte atteinte." : vente ? "Une part se vend." : "Une part s'achète.") + (verifie ? " Je vérifie avec le bot, encore une à trois minutes." : " Le bot confirmera à son prochain passage.");
        boolean nuit = Guet.silence(silence, Calendar.getInstance().get(Calendar.HOUR_OF_DAY));
        nm.notify("touche", TOUCHE + k.hashCode() % 1000, new Notification.Builder(this, limite ? "s2_urgent" : nuit ? "s2_muet" : "s2_alerte").setSmallIcon(R.drawable.notif)
                .setContentTitle((limite ? "🚨 " : vente ? "💰 " : "🛒 ") + nom + (vente ? " est monté à " : " est descendu à ") + prix(p)).setLargeIcon(Nouvelles.image(this, k)).setGroup("crypto-" + k).setContentText(texte).setStyle(new Notification.BigTextStyle().bigText(texte))
                .setVisibility(Notification.VISIBILITY_PRIVATE).setContentIntent(ouvrir).setAutoCancel(true).build());
    }

    /** Le bot est passé : ses propres notifications sont affichées. On retire les nôtres, sauf si l'ordre attend encore. */
    private void conclure(NotificationManager nm, JSONObject touches, JSONArray guet, boolean passe) throws Exception {
        java.util.HashSet<String> restent = new java.util.HashSet<>();
        for (int i = 0; guet != null && i < guet.length(); i++) {
            JSONArray o = guet.getJSONObject(i).getJSONArray("o");
            for (int j = 0; j < o.length(); j++) restent.add(guet.getJSONObject(i).getString("k") + o.getJSONArray(j).getString(0) + o.getJSONArray(j).getDouble(1));
        }
        PendingIntent ouvrir = PendingIntent.getActivity(this, 0, new Intent(this, Principale.class), PendingIntent.FLAG_IMMUTABLE);
        java.util.ArrayList<String> tous = new java.util.ArrayList<>();
        for (java.util.Iterator<String> it = touches.keys(); it.hasNext(); ) tous.add(it.next());
        for (String id : tous) {
            JSONObject d = touches.getJSONObject(id);
            int n = TOUCHE + d.getString("k").hashCode() % 1000;
            if (!restent.contains(id)) {
                touches.remove(id);
                nm.cancel("touche", n);
            } else if (System.currentTimeMillis() - d.getLong("t") < 10 * 60_000L) {
                nm.notify("touche", n, new Notification.Builder(this, "s2_muet").setSmallIcon(R.drawable.notif).setContentTitle("⏳ " + d.getString("nom") + " : pas encore").setLargeIcon(Nouvelles.image(this, d.getString("k"))).setGroup("crypto-" + d.getString("k"))
                        .setContentText(passe ? "Le prix de Revolut X n'y est pas tout à fait. L'ordre attend toujours." : "Le bot n'a pas répondu. L'ordre est toujours chez Revolut X.")
                        .setContentIntent(ouvrir).setAutoCancel(true).build());
            }
        }
    }
}
