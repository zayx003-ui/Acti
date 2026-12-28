package fr.acti.alarme;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;

/** Toutes les 15 minutes : si le téléphone a arrêté l'alarme, on la relance, ou on le dit. */
public class Reveil extends JobService {
    static void prevoir(Context c) {
        c.getSystemService(JobScheduler.class).schedule(new JobInfo.Builder(1, new ComponentName(c, Reveil.class)).setPeriodic(15 * 60_000L).setPersisted(true).build());
    }

    @Override
    public boolean onStartJob(JobParameters p) {
        if (!Garde.demarrer(this)) {
            Garde.canaux(this);
            getSystemService(NotificationManager.class).notify(2, new Notification.Builder(this, "signal").setSmallIcon(R.drawable.notif).setContentTitle("L'alarme s'est arrêtée")
                    .setContentText("Le téléphone l'a coupée. Touche ici pour la relancer.").setAutoCancel(true)
                    .setContentIntent(PendingIntent.getActivity(this, 0, new Intent(this, Ecran.class), PendingIntent.FLAG_IMMUTABLE)).build());
        }
        return false;
    }

    @Override
    public boolean onStopJob(JobParameters p) {
        return false;
    }
}
