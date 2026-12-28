package fr.acti.alarme;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;

/** Les bougies publiques de Binance (sans compte, sans clé) pour une crypto et une durée. Rien ici ne peut acheter ou vendre. */
final class Marche {
    static final String[][] CRYPTOS = {{"BTC", "Bitcoin"}, {"ETH", "Ether"}, {"SOL", "Solana"}, {"XRP", "XRP"}, {"BNB", "BNB"}, {"DOGE", "Dogecoin"}, {"ADA", "Cardano"}, {"TRX", "Tron"},
            {"LINK", "Chainlink"}, {"AVAX", "Avalanche"}, {"SUI", "Sui"}, {"XLM", "Stellar"}, {"LTC", "Litecoin"}, {"HBAR", "Hedera"}, {"DOT", "Polkadot"}, {"SHIB", "Shiba Inu"}, {"PEPE", "Pepe"},
            {"UNI", "Uniswap"}, {"AAVE", "Aave"}, {"NEAR", "Near"}, {"ICP", "ICP"}, {"APT", "Aptos"}, {"ETC", "Ethereum Classic"}, {"ARB", "Arbitrum"}, {"ATOM", "Cosmos"}, {"ENA", "Ethena"},
            {"BONK", "Bonk"}, {"FLOKI", "Floki"}, {"WIF", "Dogwifhat"}, {"TRUMP", "Trump"}, {"RENDER", "Render"}, {"FET", "Fetch.ai"}, {"INJ", "Injective"}, {"TIA", "Celestia"}};
    static final int GARDE = 500;
    final String paire, nom;
    final long pas;
    final List<double[]> finies = new ArrayList<>();
    boolean inconnue;

    Marche(String paire, int minutes) {
        this.paire = paire;
        this.pas = minutes * 60_000L;
        this.nom = minutes == 60 ? "1h" : minutes + "m";
    }

    /** Ajoute les bougies finies depuis la dernière fois. Rend leur nombre. La dernière reçue est encore en cours : elle ne compte pas. */
    int avancer(long now) throws IOException {
        if (inconnue) return 0;
        long derniere = finies.isEmpty() ? 0 : (long) finies.get(finies.size() - 1)[0];
        long manque = finies.isEmpty() ? GARDE : (now - derniere) / pas + 1;
        if (manque >= GARDE) {
            finies.clear();
            derniere = 0;
            manque = GARDE;
        }
        List<double[]> r = lire(telecharger("https://data-api.binance.vision/api/v3/klines?symbol=" + paire + "USDT&interval=" + nom + "&limit=" + Math.max(3, manque + 1)));
        int n = 0;
        for (int i = 0; i < r.size() - 1; i++) if (r.get(i)[0] > derniere) {
            finies.add(r.get(i));
            n++;
        }
        while (finies.size() > GARDE) finies.remove(0);
        return n;
    }

    /** [[heure,"ouverture","haut","bas","clôture",…],…] */
    static List<double[]> lire(String s) {
        List<double[]> r = new ArrayList<>();
        s = s.trim();
        if (s.length() < 5) return r;
        for (String x : s.substring(2, s.length() - 2).split("\\],\\s*\\[")) {
            String[] c = x.replace("\"", "").split(",");
            double[] b = new double[5];
            for (int i = 0; i < 5; i++) b[i] = Double.parseDouble(c[i].trim());
            r.add(b);
        }
        return r;
    }

    private String telecharger(String u) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(u).openConnection();
        h.setConnectTimeout(8000);
        h.setReadTimeout(8000);
        int code = h.getResponseCode();
        try (InputStream e = code < 400 ? h.getInputStream() : h.getErrorStream()) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] t = new byte[8192];
            for (int n; e != null && (n = e.read(t)) > 0; ) o.write(t, 0, n);
            String r = o.toString("UTF-8");
            if (code < 400) return r;
            if (r.contains("-1121")) {  // cette paire n'existe pas ou plus
                inconnue = true;
                return "";
            }
            throw new IOException("Réponse " + code);
        }
    }
}
