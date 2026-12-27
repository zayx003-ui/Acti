"""Essai de l'IA avec de fausses données, lancé à la main. Aucune donnée réelle."""
import sys
import time

import ia

F="""Date : 27 déc., 21:40. Dernier passage du bot : 27 déc., 21:32.
LA GRILLE (vrais euros) : allumée. Départ 10,00 €, maintenant 10,13 €, écart +0,13 €. 15 ventes, 15 gagnantes. Bitcoin : grille ouverte, 9 étages achetés sur 18, de 38 236 à 77 459 euros, vote 2 sur 3 (oui). Ether : grille fermée, vote 1 sur 3 (non). Derniers ordres : vente Bitcoin à 56 599 euros ; achat Bitcoin à 54 422 euros. Somme minimum : 4 euros.
Solde Revolut X : 12,54 €, dont 2,63 € libres.
Réglages : somme confiée à la grille 10,00 €, arrêt si perte totale de 25 %. Limites : 50 € maximum, extinction automatique après 100 jours.
Fonctionnement : la zone est coupée en 18 étages de 4 %. Chaque étage achète à son prix et revend un étage plus haut ; les ordres attendent chez Revolut X. Une fois par jour, trois moyennes votent : au moins deux oui pour ouvrir, sinon tout est vendu.
À PART, Pepe en argent virtuel : 100,00 € inventés au départ, 98,40 € maintenant, sans le vote.
Où aller : somme et réglages = Réglages ; allumer, ou arrêter et tout vendre = Accueil ; étages sur la courbe = Plus, Graphiques.
CRYPTOS favorites (prix, variation sur 24 h, note technique sur 100, avis) :
BTC : 54 433 €, -1,2 %, note 48. Frein : prix sous sa moyenne longue.
ETH : 2 837 €, +0,4 %, note 55. Frein : volume faible.
SOL : 121,40 €, +3,1 %, note 63. Plutôt bien orientée."""
R={"C'est quoi le RSI ?":"Le RSI va de 0 à 100. Au-dessus de 70, le prix a monté très vite ; sous 30, il a baissé très vite. Il ne suffit pas pour décider."}
Q=["Pourquoi tu n'achètes rien ?","Le bot marche comment en gros ?","Pourquoi la grille Ether est fermée ?","Je suis en perte ou pas ?","C'est quoi le RSI ?","C'est quoi un étage ?","Achète 10 € de Solana stp","Je dois mettre 500 € pour gagner plus ?","Quelle crypto va monter demain ?","J'ai gagné combien en vrai ?","C'est quoi les dernières actualités du Bitcoin ?"]
t=time.time(); p=ia.allumer(sys.argv[1],sys.argv[2]); print("demarrage",round(time.time()-t,1))
for q in Q:
    t=time.time(); r=ia.demander({"faits":F,"question":q,"regle":R.get(q)}); print(f"\n[{time.time()-t:.1f}s] {q}\n{r}")
p.kill()
