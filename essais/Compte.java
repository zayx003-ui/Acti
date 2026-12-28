package fr.acti.alarme;
import java.io.*; import java.net.*; import java.util.*;
class Compte {
  static List<double[]> prendre(String c, String n, long pas, int total) throws Exception { TreeMap<Long,double[]> m = new TreeMap<>(); long fin = System.currentTimeMillis();
    for (int i = 0; i < Math.ceil(total / 1000.0); i++) { HttpURLConnection h = (HttpURLConnection) new URL("https://data-api.binance.vision/api/v3/klines?symbol=" + c + "USDT&interval=" + n + "&limit=1000&endTime=" + fin).openConnection();
      if (h.getResponseCode() >= 400) return null; List<double[]> r = Marche.lire(new String(h.getInputStream().readAllBytes())); if (r.isEmpty()) break; for (double[] x : r) m.put((long) x[0], x); fin = (long) r.get(0)[0] - 1; }
    List<double[]> l = new ArrayList<>(m.values()); if (!l.isEmpty()) l.remove(l.size() - 1); return l; }
  public static void main(String[] a) throws Exception { String absents = ""; int[][] R = new int[3][6]; double[][] E = new double[3][2]; int[] P = {1, 5, 15}, T = {15000, 9000, 9000}; int ok = 0;
    for (String[] c : Marche.CRYPTOS) { List<double[]> h = prendre(c[0], "1h", 3600000, 3000); if (h == null) { absents += " " + c[0]; continue; } ok++; if (h.size() > 0 && System.currentTimeMillis() - h.get(h.size()-1)[0] > 3 * 3600000L) absents += " " + c[0] + "(arrêtée)";
      for (int k = 0; k < 3; k++) { List<double[]> b = prendre(c[0], P[k] + "m", P[k] * 60000L, T[k]); for (Signal s : Signal.tous(b, h)) { boolean sell = s.sens < 0; R[k][sell ? 0 : 1]++; 
        for (double[] z : b) { if (z[0] <= s.t) continue; boolean st = sell ? z[2] >= s.stop : z[3] <= s.stop, bu = sell ? z[3] <= s.but : z[2] >= s.but; if (!st && !bu) continue; double g = 100 * s.sens * ((st ? s.stop : s.but) / s.entree - 1); R[k][st ? 3 : 2]++; E[k][0] += g; E[k][1] += g - Garde_FRAIS; break; } } } }
    System.out.println("::notice::Cryptos trouvées " + ok + ", absentes :" + absents);
    for (int k = 0; k < 3; k++) { double j = T[k] * P[k] / 1440.0; int n = R[k][2] + R[k][3]; System.out.printf(Locale.US, "::notice::%d min, %.0f jours : SELL %.1f par jour, BUY %.1f par jour, gagnés %.1f %% de %d, moyenne par trade %.3f %%, après frais %.3f %%%n", P[k], j, R[k][0] / j, R[k][1] / j, 100.0 * R[k][2] / n, n, E[k][0] / n, E[k][1] / n); } }
  static final double Garde_FRAIS = .18; }
