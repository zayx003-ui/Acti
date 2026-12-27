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

    /** Gain ou perte de toute la grille, en % de la somme de départ, au prix du moment. `tenu` : valeur des cryptos encore tenues. */
    static double gain(double euros, double tenu, double frais, double somme) {
        return somme > 0 ? 100 * ((euros + tenu * (1 - frais / 100)) / somme - 1) : 0;
    }

    static boolean silence(boolean demande, int heure) {
        return demande && (heure >= 22 || heure < 8);
    }

    /** Nom de la crypto chez Kraken. */
    static String kraken(String k) {
        return "BTC".equals(k) ? "XBT" : k;
    }
}
