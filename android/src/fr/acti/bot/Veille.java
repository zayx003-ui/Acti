package fr.acti.bot;

import android.app.job.JobParameters;
import android.app.job.JobService;

/** Toutes les 15 minutes environ, regarde si le bot a quelque chose à dire, et relance le suivi en direct s'il a été coupé. */
public class Veille extends JobService {
    @Override
    public boolean onStartJob(JobParameters p) {
        new Thread(() -> {
            boolean rate = false;
            try {
                new Nouvelles(this).verifier();
            } catch (Exception e) {
                rate = true;
            }
            Suivi.demarrer(this);
            jobFinished(p, rate);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters p) {
        return true;
    }
}
