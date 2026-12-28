package fr.acti.alarme;
import java.nio.file.*; import java.util.*;
class Lire { public static void main(String[] a) throws Exception { List<double[]> b = Marche.lire(new String(Files.readAllBytes(Paths.get(a[0])))), h = Marche.lire(new String(Files.readAllBytes(Paths.get(a[1]))));
 for (Signal s : Signal.tous(b, h)) System.out.println(s.t + " " + s.sens + " " + String.format(Locale.US, "%.6f %.6f %.6f", s.entree, s.stop, s.but)); } }
