package fr.acti.bot;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

import org.json.JSONObject;

import java.text.NumberFormat;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Widget large : solde Revolut X et état du bot. Les données viennent de Veille, déjà déchiffrées dans l'appli. */
public class WidgetSolde extends AppWidgetProvider {
    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        dessiner(c);
    }

    private static String euros(double v, boolean signe) {
        NumberFormat f = NumberFormat.getNumberInstance(Locale.FRANCE);
        f.setMinimumFractionDigits(2);
        f.setMaximumFractionDigits(2);
        return (signe && v > 0 ? "+" : "") + f.format(v) + " €";
    }

    /** Redessine tous les widgets posés sur l'écran d'accueil. */
    static void dessiner(Context c) {
        WidgetGrand.dessiner(c);
        try {
            SharedPreferences p = c.getSharedPreferences("acti", Context.MODE_PRIVATE);
            boolean cache = p.getBoolean("discret", false);
            String brut = p.getString("widget", null);
            JSONObject d = brut == null ? null : new JSONObject(brut);
            long t = p.getLong("widget_t", 0);
            boolean vieux = System.currentTimeMillis() - t > 100 * 60_000L;
            AppWidgetManager m = AppWidgetManager.getInstance(c);
            PendingIntent ouvrir = PendingIntent.getActivity(c, 0, new Intent(c, Principale.class), PendingIntent.FLAG_IMMUTABLE);

            RemoteViews s = new RemoteViews(c.getPackageName(), R.layout.widget_solde);
            s.setOnClickPendingIntent(R.id.tout, ouvrir);
            String mot;
            if (d == null) {
                s.setTextViewText(R.id.w_solde, "ACTI");
                s.setTextViewText(R.id.w_bot, "Ouvre l'appli une fois");
                mot = "Ouvre l'appli une fois, chef";
            } else {
                String pos = d.isNull("pos") ? null : d.optString("pos");
                boolean allume = d.optBoolean("actif");
                double jour = d.optDouble("jour", 0);
                s.setTextViewText(R.id.w_titre, "Revolut X, " + new SimpleDateFormat("HH:mm", Locale.FRANCE).format(new Date(t)));
                s.setTextViewText(R.id.w_solde, d.isNull("solde") ? "Pas relié" : cache ? "••• €" : euros(d.optDouble("solde"), false));
                s.setTextViewText(R.id.w_bot, !allume && pos == null ? "Grille éteinte" : "Grille : " + (cache ? "••• €" : euros(d.optDouble("valeur", 0), false)));
                s.setTextViewText(R.id.w_jour, vieux ? "Le bot s'est endormi" : !allume ? (pos == null ? "" : "Vente en cours") : cache ? (pos == null ? "Elle attend" : "Travaille sur " + pos)
                        : "Aujourd'hui " + euros(jour, true));
                s.setTextColor(R.id.w_jour, vieux || allume && jour < -0.0004 ? 0xffff6b6b : allume && jour > 0.0004 ? 0xff3ddc84 : 0xffa3a3a3);
                mot = vieux ? "Je dors… réveille-moi !" : !allume ? "La grille est éteinte" : pos != null ? "La grille travaille : " + pos
                        : jour > 0.0004 ? "Belle journée, chef !" : "Tranquille, je surveille";
            }
            m.updateAppWidget(new ComponentName(c, WidgetSolde.class), s);
            RemoteViews q = new RemoteViews(c.getPackageName(), R.layout.widget_pepite);
            q.setOnClickPendingIntent(R.id.tout, ouvrir);
            q.setTextViewText(R.id.w_mot, mot);
            m.updateAppWidget(new ComponentName(c, WidgetPepite.class), q);
        } catch (Exception e) { /* au prochain passage */ }
    }
}
