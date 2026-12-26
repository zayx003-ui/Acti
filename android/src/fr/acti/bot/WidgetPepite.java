package fr.acti.bot;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;

/** Petit widget : Pépite et une phrase, sans montant. */
public class WidgetPepite extends AppWidgetProvider {
    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        WidgetSolde.dessiner(c);
    }
}
