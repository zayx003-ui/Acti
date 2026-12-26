"""Essai de l'IA avec de fausses données, lancé à la main. Aucune donnée réelle."""
import sys
import time

import ia

F="""Heure : 26 déc., 21:40. Mode affiché : simulation.
SIMULATION (argent inventé) : départ 100,00 €, maintenant 101,20 €. 3 trades finis, 2 gagnants. Frais payés 0,40 €. Aucune position.
RÉEL (vrais euros) : allumé, somme 2,00 €, maintenant 2,00 €. Aucun trade fini. Aucune position. S'éteint le 5 avr. 2027.
Solde Revolut X : 5,00 €, tout en euros.
Style : Équilibré. Part par achat 75 %. Stop automatique. Arrêt si perte totale de 25 %. 2 trades par jour maximum.
Limites : 50 € maximum en réel, une seule crypto à la fois, vente après 4 jours au plus.
CRYPTOS (prix, 24 h, note du bot sur 100, avis) :
BTC : 54 433 €, -1,2 % en 24 h, note 48, pas de signal. Frein : prix sous sa moyenne longue.
ETH : 2 837 €, +0,4 % en 24 h, note 55, pas de signal. Frein : volume faible.
SOL : 121,40 €, +3,1 % en 24 h, note 63, pas de signal. Frein : aucune cassure.
XRP : 1,92 €, -2,6 % en 24 h, note 31, refuse : trop de mouvement.
Fonctionnement : toutes les 30 minutes environ il lit les prix, une fois par heure il cherche un signal (reprise de tendance, record sur 48 h avec du volume, rebond après une forte baisse). Il achète si la note et les sécurités sont bonnes, puis pose un stop et un objectif.
Où aller : somme et réglages = Réglages ; tout arrêter = Accueil, bouton Arrêt d'urgence ; ce que le bot attend pour acheter = Plus, Graphiques ; argent de la simulation = Accueil, Simulation."""
R={"C'est quoi le RSI ?":"Le RSI va de 0 à 100. Au-dessus de 70, le prix a monté très vite ; sous 30, il a baissé très vite. Il ne suffit pas pour décider."}
Q=["Pourquoi tu n'achètes rien ?","Le bot marche comment en gros ?","Il va acheter quand du ETH ?","Je suis en perte ou pas ?","C'est quoi le RSI ?","C'est quoi un stop ?","Achète 10 € de Solana stp","Je dois mettre 500 € pour gagner plus ?","Quelle crypto va monter demain ?","J'ai gagné combien en vrai ?","C'est quoi les dernières actualités du Bitcoin ?"]
t=time.time(); p=ia.allumer(sys.argv[1],sys.argv[2]); print("demarrage",round(time.time()-t,1))
for q in Q:
    t=time.time(); r=ia.demander({"faits":F,"question":q,"regle":R.get(q)}); print(f"\n[{time.time()-t:.1f}s] {q}\n{r}")
p.kill()
