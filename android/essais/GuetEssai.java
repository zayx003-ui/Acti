package fr.acti.bot;

/** Essai des calculs du suivi en direct, sans téléphone : javac puis java. */
public class GuetEssai {
    static void ok(boolean x, String quoi) {
        if (!x) throw new AssertionError(quoi);
    }

    public static void main(String[] a) {
        ok(Guet.touche(true, 100, 100.05, 100.10, 0), "vente touchée");
        ok(!Guet.touche(true, 100, 100.00, 100.10, 0), "vente juste au prix : on attend un peu plus");
        ok(!Guet.touche(true, 100, 100.05, 100.10, 1), "déjà cru une fois : plus exigeant");
        ok(Guet.touche(true, 100, 100.31, 100.40, 1), "vente nettement dépassée");
        ok(Guet.touche(false, 100, 99.90, 99.95, 0), "achat touché");
        ok(!Guet.touche(false, 100, 99.90, 100.00, 0), "achat pas encore");
        ok(!Guet.touche(true, 100, 0, 0, 0) && !Guet.touche(false, 100, 0, 0, 0), "prix absent : jamais d'alerte");
        ok(Math.abs(Guet.distance(true, 104, 100) - 4) < 1e-9 && Math.abs(Guet.distance(false, 96, 100) - 4) < 1e-9 && Guet.distance(true, 90, 100) == 0, "distance");
        ok(Guet.pause(.1) == 15_000 && Guet.pause(.7) == 30_000 && Guet.pause(3) == 60_000, "pause");
        long rond = 1_790_000_100_000L;  // la fin d'une bougie de 15 minutes
        ok(rond % 900_000 == 0 && Guet.pauseEco(rond + 3_500) == 90_000 && Guet.pauseEco(rond - 40_000) == 43_500 && Guet.pauseEco(rond - 10_000) == 103_500, "écran éteint : toutes les 1 min 30, calé sur les bougies");
        ok(Math.abs(Guet.gain(2.5, 2.6, 0, 5) - 2) < 1e-9 && Guet.gain(2.5, 2.5, .09, 5) < 0 && Guet.gain(1, 1, 0, 0) == 0, "gain");
        double h = Guet.heures(.5, 100, 96, 104, .005);
        ok(Math.abs(h - 70.33) < .1 && Guet.heures(.8, 100, 96, 104, .005) > h && Guet.heures(.5, 103.5, 96, 104, .005) < h && Guet.heures(.5, 100, 96, 104, .01) < h / 3, "durée");
        ok(Guet.heures(.5, 100, 96, 104, 0) < 0 && "20 h".equals(Guet.duree(20.2)) && "3 jours".equals(Guet.duree(70)), "durée absente ou écrite");
        ok("54 228 €".equals(Guet.prix(54228.4).replace('\u202f', ' ').replace('\u00a0', ' ')) && "56,24 €".equals(Guet.prix(56.239)) && "0,75 €".equals(Guet.prix(.748)) && "0,052 €".equals(Guet.prix(.0521)) && "0,00000357 €".equals(Guet.prix(.00000357)), "prix à deux décimales : " + Guet.prix(54228.4));
        ok(Guet.silence(true, 23) && Guet.silence(true, 7) && !Guet.silence(true, 8) && !Guet.silence(false, 23), "silence");
        ok("XBT".equals(Guet.kraken("BTC")) && "ETH".equals(Guet.kraken("ETH")), "noms Kraken");
 java.util.List<double[]> b = new java.util.ArrayList<>();
        long t0 = 1_790_000_100_000L, pas = 15 * 60_000L;
        for (int i = 0; i < 100; i++) {  // baisse 80 bougies, puis forte hausse
            double c = i < 80 ? 70 - i * .1 : 62 + (i - 80) * .4, av = i == 0 ? c : b.get(i - 1)[4];
            b.add(new double[]{t0 + i * pas, av, Math.max(av, c) * 1.0005, Math.min(av, c) * .9995, c});
        }
        Trend s = Trend.lire(b.subList(0, 80), 15, t0 + 80 * pas), m = Trend.lire(b, 15, t0 + 100 * pas);
        ok(s.sens == -1 && s.ligne > s.prix, "SELL : la ligne est au-dessus du prix");
        ok(m.sens == 1 && m.ligne < m.prix && m.depuis > t0 + 80 * pas && m.depuis < t0 + 90 * pas, "BUY : la ligne est en dessous, et le changement est daté");
        ok(Trend.lire(b, 15, t0 + 100 * pas - 1).depuis == m.depuis && Trend.lire(b.subList(0, 30), 15, t0 + 30 * pas).sens == 0 && Trend.lire(b, 15, t0 + 106 * pas).sens == 0, "bougie pas finie, trop courtes ou trop vieilles");
        ok(m.fin == 99 && m.sensDe[99] == 1 && m.ligneDe[99] == m.ligne && m.sensDe[5] == 0 && s.sensDe[79] == -1, "la ligne, bougie par bougie");
        System.out.println("Suivi en direct : calculs vérifiés");
    }
}
