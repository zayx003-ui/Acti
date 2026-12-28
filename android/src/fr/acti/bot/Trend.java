package fr.acti.bot;

import java.util.List;

/** SuperTrend (10 bougies, x 3), sans rien d'Android. Même calcul que scalp.py et que la page. Une bougie : {heure en ms, ouverture, haut, bas, clôture}. */
final class Trend {
    /** 1 : BUY, -1 : SELL, 0 : pas assez de bougies. */
    int sens;
    /** La ligne, l'heure où le sens a changé, le dernier prix. */
    double ligne, prix;
    long depuis;
    /** Bougie par bougie, pour le dessin : la ligne et le sens (0 : pas encore connu). `fin` : la dernière bougie finie. */
    double[] ligneDe;
    int[] sensDe;
    int fin = -1;

    /** Seules les bougies finies comptent : un signal annoncé ne disparaît pas. */
    static Trend lire(List<double[]> b, int minutes, long now) {
        long pas = minutes * 60_000L;
        Trend r = new Trend();
        r.ligneDe = new double[b.size()];
        r.sensDe = new int[b.size()];
        double atr = 0, somme = 0, bas = Double.NaN, haut = Double.NaN;
        int sens = 1, n = 0;
        long derniere = 0;
        for (int i = 0; i < b.size(); i++) {
            double[] x = b.get(i);
            r.prix = x[4];
            if (x[0] + pas > now) continue;
            double h = x[2], l = x[3], c = x[4], avant = i == 0 ? c : b.get(i - 1)[4];
            double v = i == 0 ? h - l : Math.max(h - l, Math.max(Math.abs(h - avant), Math.abs(l - avant)));
            somme += v;
            n++;
            derniere = (long) x[0];
            if (i < 9) continue;
            atr = i == 9 ? somme / 10 : atr + (v - atr) / 10;
            double m = (h + l) / 2, b1 = bas, h1 = haut;
            bas = m - 3 * atr;
            haut = m + 3 * atr;
            if (Double.isNaN(b1)) {
                b1 = bas;
                h1 = haut;
            }
            if (avant > b1) bas = Math.max(bas, b1);
            if (avant < h1) haut = Math.min(haut, h1);
            int neuf = sens < 0 && c > h1 ? 1 : sens > 0 && c < b1 ? -1 : sens;
            if (neuf != sens || r.depuis == 0) r.depuis = (long) x[0] + pas;
            sens = neuf;
            r.ligne = sens > 0 ? bas : haut;
            r.ligneDe[i] = r.ligne;
            r.sensDe[i] = sens;
            r.fin = i;
        }
        r.sens = n < 60 || now - derniere > 5 * pas ? 0 : sens;
        return r;
    }
}
