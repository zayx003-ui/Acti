package fr.acti.bot;

/** Les calculs du suivi en direct, sans rien d'Android : on peut les essayer partout. */
final class Guet {
    private Guet() { }

    /** Le prix a-t-il touché cet ordre ? `deja` : combien de fois on l'a déjà cru sans que le bot le confirme. On devient alors plus exigeant. */
    static boolean touche(boolean vente, double ordre, double achat, double vendu, int deja) {
        double marge = deja == 0 ? 0.0003 : 0.003;
        return achat > 0 && vendu > 0 && (vente ? achat >= ordre * (1 + marge) : vendu <= ordre * (1 - marge));
    }

    /** Chemin qui reste jusqu'à cet ordre, en %. */
    static double distance(boolean vente, double ordre, double prix) {
        return Math.max(0, vente ? 100 * (ordre / prix - 1) : 100 * (1 - ordre / prix));
    }

    /** Plus le prix est proche d'un ordre, plus on regarde souvent. */
    static long pause(double distance) {
        return distance < 0.4 ? 15_000 : distance < 1 ? 30_000 : 60_000;
    }

    /**
     * Écran éteint et sur batterie : un regard toutes les 1 min 30 (choix de la personne), calé sur l'horloge plus un instant.
     * Tous les dix regards tombent sur la fin d'une bougie de 15 minutes : un seul réveil sert alors aussi au Scalper.
     */
    static long pauseEco(long now) {
        long p = 90_000 - now % 90_000 + 3_500;
        return p < 30_000 ? p + 90_000 : p;
    }

    /** Gain ou perte de toute la grille, en % de la somme de départ, au prix du moment. `tenu` : valeur des cryptos encore tenues. */
    static double gain(double euros, double tenu, double frais, double somme) {
        return somme > 0 ? 100 * ((euros + tenu * (1 - frais / 100)) / somme - 1) : 0;
    }

    /** Chance de n'avoir touché aucun des deux prix après un temps réduit tau, en partant de x (0 : en bas, 1 : en haut). */
    private static double reste(double tau, double x) {
        double r = 0;
        for (int n = 1; n < 40; n += 2) r += 4 / Math.PI / n * Math.sin(n * Math.PI * x) * Math.exp(-n * n * Math.PI * Math.PI * tau / 2);
        return r;
    }

    /** Heures avant le prochain achat ou la prochaine vente, avec une chance p (0,5 ou 0,8). Une durée, jamais une direction. Même calcul que la page. */
    static double heures(double p, double prix, double bas, double haut, double s) {
        if (!(s > 0) || !(haut > bas) || !(bas > 0)) return -1;
        double l = Math.log(haut / bas), x = Math.max(.01, Math.min(.99, Math.log(prix / bas) / l)), a = 0, b = 5;
        for (int i = 0; i < 40; i++) {
            double m = (a + b) / 2;
            if (reste(m, x) > 1 - p) a = m;
            else b = m;
        }
        return (p == .5 ? 1.45 : 1.57) * (a + b) / 2 * l * l / s / s;
    }

    /** Deux décimales ; pour une crypto à quelques centimes ou moins, les premiers chiffres utiles. Comme la page. */
    static String prix(double x) {
        if (x > 0 && x < .1) return new java.math.BigDecimal(x).round(new java.math.MathContext(x >= .01 ? 2 : 3)).toPlainString().replace('.', ',') + " €";
        return String.format(java.util.Locale.FRANCE, x >= 1000 ? "%,.0f" : "%.2f", x) + " €";
    }

    static String duree(double h) {
        return h < 1 ? "moins d'une heure" : h < 36 ? Math.round(h) + " h" : Math.round(h / 24) + " jours";
    }

    /** Une pastille de couleur par crypto, pour les reconnaître d'un coup d'œil dans une ligne de texte. */
    static String pastille(String k) {
        switch (k) {
            case "BTC": return "🟠";
            case "ETH": return "🔷";
            case "ADA": return "🔵";
            case "LINK": return "🔗";
            case "XLM": return "⭐";
            case "ALGO": return "⚪";
            default: return "🪙";
        }
    }

    static boolean silence(boolean demande, int heure) {
        return demande && (heure >= 22 || heure < 8);
    }

    /** Nom de la crypto chez Kraken. */
    static String kraken(String k) {
        return "BTC".equals(k) ? "XBT" : k;
    }
}
