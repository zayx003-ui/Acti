package fr.acti.alarme;

import java.util.ArrayList;
import java.util.List;

/** L'indicateur BUY / SELL (FVG + OTE), sans rien d'Android. Mêmes règles que celui de TradingView. Une bougie : {heure, ouverture, haut, bas, clôture}. */
final class Signal {
    static final int NB = 50;
    static final double PETIT = .15, GRAND = 3, GAIN_MIN = 2;
    static final long HEURE = 3_600_000L;
    int sens;
    long t;
    double entree, stop, but, ratio;

    private Signal() { }

    /** Moyenne exponentielle 50 des heures finies avant l'heure de `t` : 1 si ça monte, -1 si ça descend, 0 si on ne sait pas. */
    static int tendance(List<double[]> heures, long t) {
        long limite = t / HEURE * HEURE;
        double e = 0, somme = 0, c = 0;
        int n = 0;
        for (double[] h : heures) {
            if (h[0] >= limite) break;
            c = h[4];
            n++;
            if (n <= 50) {
                somme += c;
                if (n == 50) e = somme / 50;
            } else e += 2 / 51.0 * (c - e);
        }
        return n < 50 ? 0 : c > e ? 1 : c < e ? -1 : 0;
    }

    /** Le signal né à la fin de la dernière bougie de la liste, ou null. */
    static Signal dernier(List<double[]> b, List<double[]> heures) {
        List<Signal> s = tous(b, heures);
        Signal x = s.isEmpty() ? null : s.get(s.size() - 1);
        return x != null && x.t == (long) b.get(b.size() - 1)[0] ? x : null;
    }

    /** Tous les signaux, dans l'ordre. Chaque lecture n'utilise que les bougies déjà finies. */
    static List<Signal> tous(List<double[]> b, List<double[]> heures) {
        List<Signal> r = new ArrayList<>();
        List<double[]> hauts = new ArrayList<>(), bas = new ArrayList<>();  // trous : {dessus, dessous, rang}
        double atr = 0, somme = 0;
        boolean avant = false;
        for (int i = 0; i < b.size(); i++) {
            double[] x = b.get(i);
            double o = x[1], h = x[2], l = x[3], c = x[4];
            double v = i == 0 ? h - l : Math.max(h - l, Math.max(Math.abs(h - b.get(i - 1)[4]), Math.abs(l - b.get(i - 1)[4])));
            if (i < 14) {
                somme += v;
                atr = i == 13 ? somme / 14 : 0;
            } else atr += (v - atr) / 14;
            for (double[] f : hauts) if (l <= f[1]) f[0] = Double.NaN;
            for (double[] f : bas) if (h >= f[0]) f[0] = Double.NaN;
            if (atr > 0 && i > 1) {
                double[] p = b.get(i - 2);
                if (l - p[2] > PETIT * atr && l - p[2] < GRAND * atr) garder(hauts, l, p[2], i);
                if (p[3] - h > PETIT * atr && p[3] - h < GRAND * atr) garder(bas, p[3], h, i);
            }
            boolean la = false;
            Signal s = i >= NB && atr > 0 ? lire(b, i, hauts, bas, atr) : null;
            if (s != null && s.sens == tendance(heures, s.t)) {
                la = true;
                if (!avant) r.add(s);
            }
            avant = la;
        }
        return r;
    }

    private static void garder(List<double[]> l, double dessus, double dessous, int i) {
        l.add(0, new double[]{dessus, dessous, i});
        if (l.size() > 6) l.remove(6);
    }

    private static Signal lire(List<double[]> b, int i, List<double[]> hauts, List<double[]> bas, double atr) {
        double hi = -1, lo = Double.MAX_VALUE;
        int dh = 0, dl = 0;
        for (int j = 0; j < NB; j++) {  // en cas d'égalité, la plus récente
            double[] z = b.get(i - j);
            if (z[2] > hi) { hi = z[2]; dh = j; }
            if (z[3] < lo) { lo = z[3]; dl = j; }
        }
        if (dh == dl) return null;
        boolean up = dl > dh;
        double g = hi - lo, zh = up ? hi - .5 * g : lo + .786 * g, zb = up ? hi - .786 * g : lo + .5 * g;
        double[] trou = null;
        for (double[] f : up ? hauts : bas)
            if (!Double.isNaN(f[0]) && f[2] >= i - Math.max(dh, dl) && f[0] > zb && f[1] < zh) { trou = f; break; }
        if (trou == null) return null;
        double[] x = b.get(i);
        double o = x[1], h = x[2], l = x[3], c = x[4];
        double prix = up ? Math.min(trou[0], zh) : Math.max(trou[1], zb), stop = up ? zb - .25 * atr : zh + .25 * atr, but = up ? hi : lo;
        if (prix == stop || c == stop || Math.abs(but - prix) / Math.abs(prix - stop) < GAIN_MIN || Math.abs(but - c) / Math.abs(c - stop) < GAIN_MIN) return null;
        if (!(up ? l <= prix && c > o && c > stop : h >= prix && c < o && c < stop)) return null;
        Signal s = new Signal();
        s.sens = up ? 1 : -1;
        s.t = (long) x[0];
        s.entree = c;
        s.stop = stop;
        s.but = but;
        s.ratio = Math.abs(but - c) / Math.abs(c - stop);
        return s;
    }
}
