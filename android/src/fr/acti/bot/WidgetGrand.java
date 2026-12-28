package fr.acti.bot;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.DashPathEffect;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.os.SystemClock;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.NumberFormat;
import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Le grand widget : quatre pages qui défilent (argent, Scalper, ce qui bouge, derniers ordres) et Pépite animé.
 * Les montants viennent du bot, déjà déchiffrés par Nouvelles. Les prix du moment viennent de Kraken (public) : pour les yeux seulement.
 * Il se met à jour écran allumé, et ne peut ni acheter, ni vendre.
 */
public class WidgetGrand extends AppWidgetProvider {
    private static final String TIC = "fr.acti.bot.TIC", SUIVANT = "fr.acti.bot.SUIVANT";
    private static final int BLANC = 0xffffffff, GRIS = 0xffa3a3a3, VERT = 0xff3ddc84, ROUGE = 0xffff6b6b;
    private static final Object VERROU = new Object();
    private static volatile long dernier;

    // ------------------------------------------------------------------ vie du widget
    private static int[] poses(Context c) {
        return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c, WidgetGrand.class));
    }

    /** Vrai si le widget est posé et que l'écran est allumé : sinon, rien à mettre à jour. */
    static boolean regarde(Context c) {
        return c.getSystemService(PowerManager.class).isInteractive() && poses(c).length > 0;
    }

    @Override
    public void onReceive(Context c, Intent i) {
        if (TIC.equals(i.getAction())) plusTard(c, true);
        else if (SUIVANT.equals(i.getAction())) {
            RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget_grand);
            v.showNext(R.id.g_pages);
            AppWidgetManager.getInstance(c).partiallyUpdateAppWidget(poses(c), v);
        } else super.onReceive(c, i);
    }

    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        dessiner(c);
        plusTard(c, true);
    }

    @Override
    public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, Bundle o) {
        dessiner(c);
    }

    @Override
    public void onDisabled(Context c) {
        c.getSystemService(AlarmManager.class).cancel(tic(c));
    }

    /** Lit les prix hors du fil principal, puis redessine. */
    private void plusTard(Context c, boolean force) {
        PendingResult fin = goAsync();
        new Thread(() -> {
            try {
                rafraichir(c, force);
            } finally {
                fin.finish();
            }
        }).start();
    }

    private static PendingIntent tic(Context c) {
        return PendingIntent.getBroadcast(c, 90, new Intent(c, WidgetGrand.class).setAction(TIC), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** Prochain réveil : à la fin de la bougie, ou au bout d'une à deux minutes. RTC sans WAKEUP : écran éteint, il attend. */
    private static void programmer(Context c, int minutes, boolean tient) {
        long now = System.currentTimeMillis(), pas = minutes * 60_000L, bougie = now / pas * pas + pas + 4_000, t = Math.min(bougie, now + (tient ? 60_000 : 120_000));
        AlarmManager a = c.getSystemService(AlarmManager.class);
        try {
            if (Build.VERSION.SDK_INT < 31 || a.canScheduleExactAlarms()) a.setExact(AlarmManager.RTC, t, tic(c));
            else a.set(AlarmManager.RTC, t, tic(c));
        } catch (RuntimeException e) {
            a.set(AlarmManager.RTC, t, tic(c));
        }
    }

    // ------------------------------------------------------------------ données
    private static JSONObject json(String s) {
        try {
            return s == null || s.isEmpty() ? new JSONObject() : new JSONObject(s);
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    /** La crypto du Scalper : celle du trade en cours, sinon celle choisie dans l'appli. {code, nom, minutes} */
    private static String[] choix(SharedPreferences p, JSONObject g) {
        JSONObject x = g.optJSONObject("pos");
        if (x == null) x = json(p.getString("scalp_choix", ""));
        String k = x.optString("k", "SOL");
        int m = x.optInt("m", 15);
        return k.matches("[A-Z]{2,6}") && m >= 1 && m <= 60 ? new String[]{k, x.optString("n", "SOL".equals(k) ? "Solana" : k), "" + m} : new String[]{"SOL", "Solana", "15"};
    }

    /** Prix et bougies chez Kraken. Une panne laisse les derniers chiffres connus, avec leur heure. */
    static void rafraichir(Context c, boolean force) {
        synchronized (VERROU) {
            if (poses(c).length == 0 || !force && System.currentTimeMillis() - dernier < 45_000) return;
            dernier = System.currentTimeMillis();
            SharedPreferences p = c.getSharedPreferences("acti", Context.MODE_PRIVATE);
            JSONObject d = json(p.getString("widget", null)), g = d.optJSONObject("grand") == null ? new JSONObject() : d.optJSONObject("grand");
            String[] q = choix(p, g);
            int m = Integer.parseInt(q[2]);
            try {
                long now = System.currentTimeMillis();
                List<double[]> b = Scalpeur.bougies(q[0], m);
                Trend t = Trend.lire(b, m, now);
                JSONArray l = new JSONArray();
                for (int i = Math.max(0, b.size() - 48); i < b.size(); i++) {
                    double[] x = b.get(i);
                    int j = Math.min(i, t.fin);  // la bougie en cours garde la ligne de la précédente
                    l.put(new JSONArray().put((long) x[0]).put(x[1]).put(x[2]).put(x[3]).put(x[4]).put(j >= 0 && t.sensDe[j] != 0 ? t.ligneDe[j] : 0).put(j >= 0 ? t.sensDe[j] : 0));
                }
                p.edit().putString("grand_bougies", new JSONObject().put("k", q[0]).put("m", m).put("t", now).put("sens", t.sens).put("depuis", t.depuis).put("ligne", t.ligne).put("prix", t.prix).put("b", l).toString()).apply();
            } catch (Exception e) { /* pas de réseau */ }
            try {
                JSONArray guet = d.optJSONArray("guet");
                if (guet != null && guet.length() > 0) {
                    StringBuilder noms = new StringBuilder();
                    for (int i = 0; i < guet.length(); i++) noms.append(i == 0 ? "" : ",").append(Guet.kraken(guet.getJSONObject(i).getString("k"))).append("EUR");
                    JSONObject r = new JSONObject(new String(Nouvelles.telecharger("https://api.kraken.com/0/public/Ticker?pair=" + noms), "UTF-8")).getJSONObject("result"), px = new JSONObject();
                    for (int i = 0; i < guet.length(); i++) {
                        String k = guet.getJSONObject(i).getString("k"), x = Guet.kraken(k);
                        JSONObject t = r.optJSONObject("X" + x + "ZEUR") != null ? r.optJSONObject("X" + x + "ZEUR") : r.optJSONObject(x + "EUR");
                        if (t != null) px.put(k, t.getJSONArray("b").getDouble(0));
                    }
                    p.edit().putString("grand_prix", px.put("t", System.currentTimeMillis()).toString()).apply();
                }
            } catch (Exception e) { /* pas de réseau */ }
            dessiner(c);
            programmer(c, m, g.optJSONObject("pos") != null);
        }
    }

    // ------------------------------------------------------------------ écriture
    private static String nombre(double v, int n) {
        NumberFormat f = NumberFormat.getNumberInstance(Locale.FRANCE);
        f.setMinimumFractionDigits(n);
        f.setMaximumFractionDigits(n);
        return f.format(v);
    }

    private static String euros(double v, boolean signe, boolean cache) {
        return cache ? "••• €" : (signe && v > 0 ? "+" : "") + nombre(Math.abs(v) < 0.0005 ? 0 : v, 2) + " €";
    }

    private static int ton(double v) {
        return v > 0.0004 ? VERT : v < -0.0004 ? ROUGE : BLANC;
    }

    private static String heure(long t) {
        Calendar a = Calendar.getInstance(), b = Calendar.getInstance();
        b.setTimeInMillis(t);
        boolean jour = a.get(Calendar.DAY_OF_YEAR) == b.get(Calendar.DAY_OF_YEAR) && a.get(Calendar.YEAR) == b.get(Calendar.YEAR);
        return new SimpleDateFormat(jour ? "HH:mm" : "d MMM, HH:mm", Locale.FRANCE).format(new Date(t));
    }

    /** Ouvre l'appli sur un écran précis. */
    private static PendingIntent ouvrir(Context c, String ecran, int n) {
        return PendingIntent.getActivity(c, 80 + n, new Intent(Intent.ACTION_VIEW, Uri.parse("acti://ecran/" + Uri.encode(ecran)), c, Principale.class), PendingIntent.FLAG_IMMUTABLE);
    }

    // ------------------------------------------------------------------ dessin
    static void dessiner(Context c) {
        try {
            AppWidgetManager m = AppWidgetManager.getInstance(c);
            for (int id : poses(c)) {
                Bundle o = m.getAppWidgetOptions(id);
                int l = o.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 0), h = o.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 0);
                m.updateAppWidget(id, construire(c, l > 0 ? l : 340, h > 0 ? h : 360));
            }
        } catch (Exception e) { /* au prochain passage */ }
    }

    static RemoteViews construire(Context c, int largeur, int hauteur) throws Exception {
        SharedPreferences p = c.getSharedPreferences("acti", Context.MODE_PRIVATE);
        boolean cache = p.getBoolean("discret", false);
        JSONObject d = json(p.getString("widget", null)), g = d.optJSONObject("grand") == null ? new JSONObject() : d.optJSONObject("grand"), bg = json(p.getString("grand_bougies", null)), px = json(p.getString("grand_prix", null));
        long now = System.currentTimeMillis(), t = p.getLong("widget_t", 0);
        boolean pret = d.length() > 0, vieux = pret && now - t > 100 * 60_000L, allume = d.optBoolean("actif");
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget_grand);
        float dp = c.getResources().getDisplayMetrics().density;
        int L = Math.max(200, Math.min(1100, Math.round((largeur - 28) * dp))), libre = Math.max(120, hauteur - 28 - 80);

        // --- la grille au prix du moment
        double valeur = d.optDouble("valeur", 0), jour = d.optDouble("jour", 0), total = g.optDouble("total", 0), vite = -1;
        String prochain = null;
        JSONArray guet = d.optJSONArray("guet");
        if (guet != null && guet.length() > 0 && now - px.optLong("t", 0) < 15 * 60_000L) {
            double euros = d.optDouble("reste", 0), tenu = 0;
            boolean complet = d.has("somme");
            for (int i = 0; i < guet.length(); i++) {
                JSONObject x = guet.getJSONObject(i);
                double prix = px.optDouble(x.getString("k"), 0), bas = x.optDouble("b", 0), haut = x.optDouble("h", 0);
                if (!(prix > 0) || !x.has("q")) {
                    complet = false;
                    continue;
                }
                tenu += x.optDouble("q", 0) * prix;
                euros += x.optDouble("e", 0);
                JSONArray o = x.getJSONArray("o");
                double dv = 99, da = 99;
                for (int j = 0; j < o.length(); j++) {
                    String s = o.getJSONArray(j).getString(0);
                    double y = o.getJSONArray(j).getDouble(1);
                    if ("v".equals(s)) dv = Math.min(dv, Guet.distance(true, y, prix));
                    else if ("a".equals(s)) da = Math.min(da, Guet.distance(false, y, prix));
                }
                double hh = Guet.heures(.5, prix, da < 99 ? prix * (1 - da / 100) : bas, dv < 99 ? prix * (1 + dv / 100) : haut, x.optDouble("s", 0));
                if (hh >= 0 && (vite < 0 || hh < vite)) {
                    vite = hh;
                    prochain = x.optString("n", x.getString("k"));
                }
            }
            if (complet) {
                double direct = euros + tenu * (1 - d.optDouble("frais", 0) / 100), ecart = direct - valeur;
                if (Math.abs(ecart) < Math.max(1, valeur) * .3) {  // un prix bizarre ne doit pas fausser l'argent affiché
                    valeur = direct;
                    jour += ecart;
                    total += ecart;
                }
            }
        }
        JSONArray sc = g.optJSONArray("sc");
        double scalp = sc == null ? 0 : sc.optDouble(0, 0), scalpJour = sc == null ? 0 : sc.optDouble(3, 0);
        JSONObject pos = g.optJSONObject("pos");
        String[] q = choix(p, g);
        boolean bon = q[0].equals(bg.optString("k")) && Integer.parseInt(q[2]) == bg.optInt("m") && bg.optJSONArray("b") != null;
        double prixScalp = bon && now - bg.optLong("t") < 15 * 60_000L ? bg.optDouble("prix", 0) : 0, gain = pos == null ? 0 : prixScalp > 0 ? pos.optDouble("q", 0) * prixScalp * (1 - pos.optDouble("f", 0)) - pos.optDouble("paye", 0) : pos.optDouble("g", 0);

        // --- en haut
        v.setTextViewText(R.id.g_titre, !pret ? "ACTI" : vieux ? "Le bot s'est endormi" : "Revolut X, " + heure(t));
        v.setTextColor(R.id.g_titre, vieux ? ROUGE : GRIS);
        v.setTextViewText(R.id.g_solde, !pret ? "Ouvre l'appli" : d.isNull("solde") ? "Pas relié" : euros(d.optDouble("solde"), false, cache));
        v.setTextViewText(R.id.g_gr, allume ? euros(total, true, cache) : "éteinte");
        v.setTextColor(R.id.g_gr, allume ? ton(total) : GRIS);
        v.setTextViewText(R.id.g_sc, euros(scalp + gain, true, cache));
        v.setTextColor(R.id.g_sc, ton(scalp + gain));
        double humeur = jour + scalpJour + gain;
        int h = !pret || vieux ? 3 : humeur > 0.004 ? 1 : humeur < -0.004 ? 2 : 0;
        int[] mines = {R.id.g_calme, R.id.g_content, R.id.g_triste, R.id.g_dort};
        for (int i = 0; i < 4; i++) v.setViewVisibility(mines[i], i == h ? View.VISIBLE : View.GONE);

        // --- page 1 : mon argent
        int h1 = Math.max(50, libre - 24 - 6 - 62 - 28), h2 = Math.max(60, libre - 28 - 20 - 6 - 28);
        v.setImageViewBitmap(R.id.g_courbe, courbe(g.optJSONArray("courbe"), g.optLong("de", 0), t, g.optDouble("part", 0), allume ? valeur : 0, L, Math.round(h1 * dp), dp, cache));
        v.setTextViewText(R.id.g_j1, allume ? euros(jour, true, cache) : "—");
        v.setTextColor(R.id.g_j1, allume ? ton(jour) : GRIS);
        v.setTextViewText(R.id.g_j2, allume ? "Elle vaut " + euros(valeur, false, cache) : "Grille éteinte");
        v.setTextViewText(R.id.g_s1, euros(scalp, true, cache));
        v.setTextColor(R.id.g_s1, ton(scalp));
        int nb = sc == null ? 0 : sc.optInt(1);
        v.setTextViewText(R.id.g_s2, nb == 0 ? "Aucun trade fini" : sc.optInt(2) + " gagné" + (sc.optInt(2) > 1 ? "s" : "") + " sur " + nb);
        v.setTextViewText(R.id.g_suite, !allume ? "La grille est éteinte, pas de trade prévu" : vite < 0 ? "Prochain trade : je calcule…" : "⏱️ Prochain trade, " + prochain + " : 1 chance sur 2 d'ici " + Guet.duree(vite));

        // --- page 2 : le Scalper
        int logo = Nouvelles.logo(c, q[0]), sens = bon ? bg.optInt("sens") : 0;
        if (logo != 0) v.setImageViewResource(R.id.g_logo, logo);
        v.setTextViewText(R.id.g_nom, q[1] + ", " + q[2] + " min");
        v.setTextViewText(R.id.g_sens, sens > 0 ? "BUY" : sens < 0 ? "SELL" : "…");
        v.setInt(R.id.g_sens, "setBackgroundResource", sens > 0 ? R.drawable.pas_vert : sens < 0 ? R.drawable.pas_rouge : R.drawable.pas_blanc);
        v.setTextViewText(R.id.g_depuis, sens == 0 ? "Les bougies arrivent" : (sens > 0 ? "Ça monte depuis " : "Ça baisse depuis ") + heure(bg.optLong("depuis")));
        long pas = Integer.parseInt(q[2]) * 60_000L, reste = pas - now % pas;
        v.setChronometer(R.id.g_chrono, SystemClock.elapsedRealtime() + reste, null, true);
        v.setImageViewBitmap(R.id.g_bougies, bougies(bon ? bg : new JSONObject(), pos, L, Math.round(h2 * dp), dp));
        if (pos != null) {
            v.setTextViewText(R.id.g_t1, "Ton trade " + euros(gain, true, cache) + "  (" + (gain > 0 ? "+" : "") + nombre(100 * gain / Math.max(1e-9, pos.optDouble("paye", 1)), 1) + " %)");
            v.setTextColor(R.id.g_t1, ton(gain));
            v.setTextViewText(R.id.g_t2, "Stop " + Guet.prix(pos.optDouble("stop")));
        } else {
            v.setTextViewText(R.id.g_t1, sens == 0 ? "Pas de trade" : sens < 0 ? "Pas de trade : il faut attendre" : now - bg.optLong("depuis") >= 3 * pas ? "C'est tard : attends le prochain BUY" : "Signal tout frais : à toi de décider");
            v.setTextColor(R.id.g_t1, sens > 0 && now - bg.optLong("depuis") < 3 * pas ? VERT : GRIS);
            v.setTextViewText(R.id.g_t2, prixScalp > 0 ? Guet.prix(prixScalp) : "");
        }

        // --- page 3 : ce qui bouge, et la pancarte
        JSONArray haut = g.optJSONArray("haut"), bas = g.optJSONArray("bas"), signes = new JSONArray();
        int nh = haut == null ? 0 : haut.length(), nbas = bas == null ? 0 : bas.length();
        for (int i = 0; i < 3; i++) {
            if (i < nbas) signes.put(bas.getJSONArray(i));
            if (i < nh) signes.put(haut.getJSONArray(i));
        }
        int[] sk = {R.id.g_k1, R.id.g_k2, R.id.g_k3, R.id.g_k4}, sv = {R.id.g_v1, R.id.g_v2, R.id.g_v3, R.id.g_v4};
        for (int i = 0; i < 4; i++) {
            if (signes.length() == 0) {
                v.setTextViewText(sk[i], "Marché");
                v.setTextViewText(sv[i], "calme");
                v.setTextColor(sv[i], 0xff0a0a0a);
                continue;
            }
            JSONArray x = signes.getJSONArray(i % signes.length());
            double y = x.getDouble(1);
            v.setTextViewText(sk[i], x.getString(0));
            v.setTextViewText(sv[i], (y < 0 ? "▼ −" : "▲ +") + nombre(Math.abs(y), 1) + " %");
            v.setTextColor(sv[i], y < 0 ? 0xffc4232b : 0xff0a7a43);
        }
        v.removeAllViews(R.id.g_haut);
        v.removeAllViews(R.id.g_bas);
        int place = libre >= 230 ? 3 : 2;
        for (int cote = 0; cote < 2; cote++) {
            JSONArray l = cote == 0 ? haut : bas;
            int ou = cote == 0 ? R.id.g_haut : R.id.g_bas, n = l == null ? 0 : Math.min(place, l.length());
            for (int i = 0; i < Math.max(1, n); i++) {
                RemoteViews x = new RemoteViews(c.getPackageName(), R.layout.g_bouge);
                if (n == 0) {
                    x.setViewVisibility(R.id.l_logo, View.GONE);
                    x.setTextViewText(R.id.l_nom, "Aucune");
                    x.setTextColor(R.id.l_nom, GRIS);
                } else {
                    String k = l.getJSONArray(i).getString(0);
                    double y = l.getJSONArray(i).getDouble(1);
                    int r = Nouvelles.logo(c, k);
                    if (r != 0) x.setImageViewResource(R.id.l_logo, r);
                    x.setTextViewText(R.id.l_nom, k);
                    x.setTextViewText(R.id.l_pct, (y > 0 ? "+" : "−") + nombre(Math.abs(y), 1) + " %");
                    x.setTextColor(R.id.l_pct, y > 0 ? VERT : ROUGE);
                }
                v.addView(ou, x);
            }
        }

        // --- page 4 : les derniers ordres
        JSONArray ordres = g.optJSONArray("ordres");
        v.removeAllViews(R.id.g_ordres);
        int no = ordres == null ? 0 : Math.min(ordres.length(), Math.max(2, (libre - 26) / 43));
        for (int i = 0; i < Math.max(1, no); i++) {
            RemoteViews x = new RemoteViews(c.getPackageName(), R.layout.g_ordre);
            if (no == 0) {
                x.setViewVisibility(R.id.l_sens, View.GONE);
                x.setViewVisibility(R.id.l_logo, View.GONE);
                x.setTextViewText(R.id.l_nom, "Aucun ordre pour l'instant");
            } else {
                JSONArray o = ordres.getJSONArray(i);
                boolean achat = "achat".equals(o.getString(3)), duScalp = "s".equals(o.getString(6));
                int r = Nouvelles.logo(c, o.getString(1));
                x.setTextViewText(R.id.l_sens, achat ? "Achat" : "Vente");
                x.setTextColor(R.id.l_sens, achat ? 0xff000000 : BLANC);
                x.setInt(R.id.l_sens, "setBackgroundResource", achat ? R.drawable.pas_blanc : R.drawable.pas_vide);
                if (r != 0) x.setImageViewResource(R.id.l_logo, r);
                x.setTextViewText(R.id.l_nom, o.getString(2));
                x.setTextViewText(R.id.l_src, duScalp ? "Scalper" : "Grille");
                x.setTextColor(R.id.l_src, duScalp ? 0xff000000 : GRIS);
                x.setInt(R.id.l_src, "setBackgroundResource", duScalp ? R.drawable.pas_jaune : R.drawable.pas_gris);
                x.setTextViewText(R.id.l_quand, heure(o.getLong(0)));
                x.setTextViewText(R.id.l_eur, euros(o.getDouble(4), false, cache));
                if (o.isNull(5)) x.setViewVisibility(R.id.l_gain, View.GONE);
                else {
                    x.setTextViewText(R.id.l_gain, euros(o.getDouble(5), true, cache));
                    x.setTextColor(R.id.l_gain, ton(o.getDouble(5)));
                }
            }
            v.addView(R.id.g_ordres, x);
        }

        // --- toucher : chaque page ouvre son écran, les points passent à la page suivante
        v.setOnClickPendingIntent(R.id.tout, ouvrir(c, "Argent", 0));
        v.setOnClickPendingIntent(R.id.g_p1, ouvrir(c, "Argent", 1));
        v.setOnClickPendingIntent(R.id.g_p2, ouvrir(c, "Scalper", 2));
        v.setOnClickPendingIntent(R.id.g_p3, ouvrir(c, "Marché", 3));
        v.setOnClickPendingIntent(R.id.g_p4, ouvrir(c, "Historique", 4));
        PendingIntent suivant = PendingIntent.getBroadcast(c, 91, new Intent(c, WidgetGrand.class).setAction(SUIVANT), PendingIntent.FLAG_IMMUTABLE);
        for (int id : new int[]{R.id.g_pt1, R.id.g_pt2, R.id.g_pt3, R.id.g_pt4}) v.setOnClickPendingIntent(id, suivant);
        return v;
    }

    private static Paint pinceau(int couleur, float taille, boolean gras) {
        Paint q = new Paint(Paint.ANTI_ALIAS_FLAG);
        q.setColor(couleur);
        q.setTextSize(taille);
        if (gras) q.setTypeface(Typeface.DEFAULT_BOLD);
        return q;
    }

    /** La valeur de la grille sur les 7 derniers jours, jusqu'au prix du moment. Le pointillé : la somme de départ. */
    private static Bitmap courbe(JSONArray l, long de, long a, double part, double maintenant, int L, int H, float dp, boolean cache) throws Exception {
        Bitmap b = Bitmap.createBitmap(L, H, Bitmap.Config.ARGB_8888);
        Canvas x = new Canvas(b);
        int n = l == null ? 0 : l.length();
        Paint txt = pinceau(GRIS, 11 * dp, false);
        if (n < 3) {
            x.drawText("La courbe arrive avec les passages du bot", 0, H / 2f, txt);
            return b;
        }
        double[] v = new double[n + (maintenant > 0 ? 1 : 0)];
        for (int i = 0; i < n; i++) v[i] = l.getDouble(i);
        if (maintenant > 0) v[n] = maintenant;
        double lo = part > 0 ? part : v[0], hi = lo;
        for (double y : v) {
            lo = Math.min(lo, y);
            hi = Math.max(hi, y);
        }
        double e = Math.max((hi - lo) * .08, hi * .002);
        lo -= e;
        hi += e;
        float bas = H - 16 * dp, droite = L - 8 * dp;
        Path p = new Path();
        float X = 0, Y = 0;
        for (int i = 0; i < v.length; i++) {
            X = 3 * dp + i * (droite - 3 * dp) / (v.length - 1);
            Y = (float) (4 * dp + (hi - v[i]) / (hi - lo) * (bas - 8 * dp));
            if (i == 0) p.moveTo(X, Y);
            else p.lineTo(X, Y);
        }
        int teinte = v[v.length - 1] >= (part > 0 ? part : v[0]) ? VERT : ROUGE;
        Path f = new Path(p);
        f.lineTo(X, bas);
        f.lineTo(3 * dp, bas);
        f.close();
        Paint q = new Paint(Paint.ANTI_ALIAS_FLAG);
        q.setShader(new LinearGradient(0, 0, 0, bas, teinte & 0x55ffffff, teinte & 0x00ffffff, Shader.TileMode.CLAMP));
        x.drawPath(f, q);
        if (part > 0) {
            Paint s = pinceau(0xff6a6a6a, 0, false);
            s.setStyle(Paint.Style.STROKE);
            s.setStrokeWidth(dp);
            s.setPathEffect(new DashPathEffect(new float[]{4 * dp, 4 * dp}, 0));
            float y = (float) (4 * dp + (hi - part) / (hi - lo) * (bas - 8 * dp));
            x.drawLine(0, y, L, y, s);
        }
        q = pinceau(teinte, 0, false);
        q.setStyle(Paint.Style.STROKE);
        q.setStrokeWidth(2.4f * dp);
        q.setStrokeJoin(Paint.Join.ROUND);
        q.setStrokeCap(Paint.Cap.ROUND);
        x.drawPath(p, q);
        q.setStyle(Paint.Style.FILL);
        x.drawCircle(X, Y, 4.5f * dp, q);
        x.drawText(de > 0 ? new SimpleDateFormat("d MMM", Locale.FRANCE).format(new Date(de)) : "", 0, H - 2 * dp, txt);
        txt.setTextAlign(Paint.Align.CENTER);
        if (part > 0) x.drawText("Pointillé : ton départ" + (cache ? "" : ", " + euros(part, false, false)), L / 2f, H - 2 * dp, txt);
        txt.setTextAlign(Paint.Align.RIGHT);
        x.drawText("maintenant", L, H - 2 * dp, txt);
        return b;
    }

    /** Les bougies, la ligne SuperTrend, les BUY et SELL, le prix du moment et, s'il y a un trade, le prix d'achat. */
    private static Bitmap bougies(JSONObject g, JSONObject pos, int L, int H, float dp) throws Exception {
        Bitmap b = Bitmap.createBitmap(L, H, Bitmap.Config.ARGB_8888);
        Canvas x = new Canvas(b);
        JSONArray l = g.optJSONArray("b");
        int n = l == null ? 0 : l.length();
        Paint txt = pinceau(GRIS, 11 * dp, false);
        if (n < 5) {
            x.drawText("Les bougies arrivent…", 0, H / 2f, txt);
            return b;
        }
        double lo = Double.MAX_VALUE, hi = 0, prix = g.getDouble("prix");
        for (int i = 0; i < n; i++) {
            JSONArray c = l.getJSONArray(i);
            lo = Math.min(lo, c.getDouble(3));
            hi = Math.max(hi, c.getDouble(2));
            if (c.getInt(6) != 0) {
                lo = Math.min(lo, c.getDouble(5));
                hi = Math.max(hi, c.getDouble(5));
            }
        }
        float marge = 56 * dp, haut = 20 * dp, bas = H - 36 * dp, pas = (L - marge) / n;
        final double bb = lo, k = (bas - haut) / Math.max(hi - lo, 1e-12);
        Paint q = pinceau(VERT, 0, false), t = pinceau(VERT, 0, false);
        t.setStyle(Paint.Style.STROKE);
        t.setStrokeWidth(2.2f * dp);
        t.setStrokeJoin(Paint.Join.ROUND);
        for (int i = 0; i < n; i++) {
            JSONArray c = l.getJSONArray(i);
            double o = c.getDouble(1), f = c.getDouble(4);
            float g0 = i * pas, m = g0 + pas / 2, e = Math.max(1.4f * dp, pas * .66f);
            q.setColor(f >= o ? VERT : ROUGE);
            x.drawRect(m - .5f * dp, (float) (bas - (c.getDouble(2) - bb) * k), m + .5f * dp, (float) (bas - (c.getDouble(3) - bb) * k), q);
            float y1 = (float) (bas - (Math.max(o, f) - bb) * k), y2 = (float) (bas - (Math.min(o, f) - bb) * k);
            x.drawRect(m - e / 2, y1, m + e / 2, Math.max(y2, y1 + dp), q);
        }
        Path ligne = null;
        int avant = 0;
        Paint mot = pinceau(0xff000000, 10.5f * dp, true);
        mot.setTextAlign(Paint.Align.CENTER);
        for (int i = 0; i < n; i++) {
            JSONArray c = l.getJSONArray(i);
            int s = c.getInt(6);
            if (s == 0) continue;
            float X = i * pas + pas / 2, Y = (float) (bas - (c.getDouble(5) - bb) * k);
            if (s != avant) {
                if (ligne != null) {
                    t.setColor(avant > 0 ? VERT : ROUGE);
                    x.drawPath(ligne, t);
                }
                ligne = new Path();
                ligne.moveTo(X, Y);
                if (avant != 0) {  // le changement de sens : étiquette BUY ou SELL
                    float cx = Math.max(17 * dp, Math.min(L - marge - 17 * dp, X)), cy = Math.max(9 * dp, Math.min(H - 24 * dp, s > 0 ? Y + 13 * dp : Y - 13 * dp));
                    q.setColor(s > 0 ? VERT : ROUGE);
                    x.drawRoundRect(new RectF(cx - 16 * dp, cy - 8 * dp, cx + 16 * dp, cy + 8 * dp), 3 * dp, 3 * dp, q);
                    x.drawText(s > 0 ? "BUY" : "SELL", cx, cy + 3.8f * dp, mot);
                }
                avant = s;
            } else ligne.lineTo(X, Y);
        }
        if (ligne != null) {
            t.setColor(avant > 0 ? VERT : ROUGE);
            x.drawPath(ligne, t);
        }
        Paint tirets = pinceau(BLANC, 0, false);
        tirets.setStyle(Paint.Style.STROKE);
        tirets.setStrokeWidth(dp);
        double achat = pos == null ? 0 : pos.optDouble("prix", 0);
        if (achat > lo && achat < hi) {
            float Y = (float) (bas - (achat - bb) * k);
            tirets.setPathEffect(new DashPathEffect(new float[]{6 * dp, 4 * dp}, 0));
            x.drawLine(0, Y, L - marge, Y, tirets);
            float yp0 = (float) (bas - (prix - bb) * k), ye = Math.abs(Y - yp0) < 20 * dp ? yp0 + (Y >= yp0 ? 20 : -20) * dp : Y;  // dans la marge, sans toucher le prix
            tirets.setPathEffect(null);
            x.drawRoundRect(new RectF(L - marge + 3.5f * dp, ye - 8.5f * dp, L - .5f * dp, ye + 8.5f * dp), 2 * dp, 2 * dp, tirets);
            txt.setColor(BLANC);
            txt.setTextAlign(Paint.Align.CENTER);
            x.drawText("Achat", L - (marge - 3 * dp) / 2, ye + 4 * dp, txt);
            txt.setTextAlign(Paint.Align.LEFT);
            txt.setColor(GRIS);
        }
        float yp = (float) (bas - (prix - bb) * k);
        tirets.setPathEffect(new DashPathEffect(new float[]{1.5f * dp, 3 * dp}, 0));
        x.drawLine(0, yp, L - marge, yp, tirets);
        String s = Guet.prix(prix).replace(" €", "");
        q.setColor(BLANC);
        x.drawRoundRect(new RectF(L - marge + 3 * dp, yp - 9 * dp, L, yp + 9 * dp), 2 * dp, 2 * dp, q);
        mot.setTextSize(Math.min(11.5f * dp, 11.5f * dp * (marge - 9 * dp) / Math.max(1, mot.measureText(s) * 11.5f / 10.5f)));
        x.drawText(s, L - (marge - 3 * dp) / 2, yp + 4 * dp, mot);
        x.drawText(heure(l.getJSONArray(0).getLong(0)), 0, H - 2 * dp, txt);
        txt.setTextAlign(Paint.Align.RIGHT);
        x.drawText(heure(g.optLong("t")), L - marge, H - 2 * dp, txt);
        return b;
    }
}
