# ACTI 2.0 : consigne de travail

Tu fais évoluer ACTI sans casser l'existant. Priorité : protéger le capital, puis dire la vérité, puis ajouter des fonctions.

## Interdits
- Allumer, prolonger, augmenter le réel, ou passer un ordre à la place du propriétaire.
- Changer une règle d'achat ou un réglage sans sa validation. Une règle trouvée au Labo n'est jamais appliquée seule.
- Écrire un montant, une position ou un message privé dans les journaux publics.
- Annoncer un module qui n'a pas été testé, ou une performance sans sa période, ses frais et sa comparaison.
- Donner à une IA le pouvoir d'acheter.

## Étapes (on ne passe à la suivante que si la précédente est réussie)
1. **Sécuriser.** Seule une version qui a réussi tous les tests tourne. Prix contrôlés avant usage. Garde séparée, avec droit de veto. Chaque signal gardé tel qu'il était, avec la version des règles et ce qui s'est passé ensuite.
2. **Labo.** Mêmes règles, vrais prix Revolut X, vrais écarts achat-vente, plusieurs cryptos. Comparer à « garder » et au hasard. Deux lancements sur les mêmes données donnent le même résultat.
3. **Meilleures règles.** Hypothèses écrites dans `labo.py` AVANT le test : note minimum 80, sans rebond, ordres d'attente. Puis régimes simples.
4. ~~Simulation pendant trois mois.~~ Retirée le 27/12/2026 à la demande du propriétaire.
5. **Interface.** Une page Intelligence, quatre onglets, peu de texte. Puis le guide.

## Une règle peut passer en réel si
- au moins 300 trades sur des données jamais utilisées pour la régler ;
- gain moyen après frais positif, même dans l'estimation basse à 95 % ;
- meilleure que 95 % des achats au hasard ;
- pire baisse sous 20 % ;
- code en direct comparé au Labo sur la même suite de prix ;
- le propriétaire valide avec son mot de passe.

Si aucune règle ne passe, le dire et ne rien changer.

## État au 27/12/2026
- Étapes 1 et 2 faites. Aucune des 7 règles rapides ne passe : la Garde bloque les achats réels (`preuve`), la simulation continue.
- Règles lentes (Bitcoin et Ether) : moyenne de 100 jours et record sur 55 jours passent les quatre contrôles propres aux règles lentes, sur des prix Binance 2018-2026. Elles tournent en direct avec de l'argent inventé (`lent.py`).
- Prochaine décision : pas avant trois mois d'essai en direct, et seulement avec l'accord du propriétaire.
- Le propriétaire a demandé un essai réel à 2 € : Mode actif et Mode lent livrés éteints en réel, 5 € au maximum, un seul à la fois, stop posé dès l'achat, allumage par mot de passe. Les cinq variantes du Mode actif perdent au Labo : c'est un essai, pas une règle prouvée.
- 27/12/2026, à la demande du propriétaire : Mode actif et Mode lent retirés ; la Garde n'attend plus une règle prouvée (il peut remettre cette attente dans Intelligence, Protections). Stop, perte totale, plafond, contrôle des prix et mot de passe pour allumer le réel ne changent pas.
- Neuf nouvelles idées testées (`labo_idees.py`), contrôle du hasard plus sévère. Une réussit 4 sur 4 : le vote de trois moyennes. Elle est suivie en direct avec 100 € inventés, et le petit creux (2 sur 4) aussi, parce qu'il achète souvent. Aucune n'est branchée sur le réel.
- Passage à l'heure pile avec 38 cryptos : plus de 4 minutes, à cause d'une question par seconde au plus. Les bougies passées sont gardées d'un passage à l'autre, et une actualisation ne bloque plus les autres boutons.
- « Apprendre des pertes » (`labo_pertes.py`) : 13 266 achats du bot rejoués, 20 cryptos, 2022 à 2026. Il perd chaque année, comme des achats au hasard (environ −0,55 % par trade, dont 0,43 % de frais et d'écart). Une seule leçon trouvée au début (éviter le matin), et elle ne tient pas à la fin. 63 façons de vendre essayées, aucune positive à la fin. Conclusion : régler le signal rapide ne sert à rien, il faut acheter moins souvent ou autrement.
- Le vote de trois moyennes sur 20 cryptos jamais vues : baisse plus petite sur 19, gagnant sur 11 seulement. Il protège, il ne garantit pas un gain.
- Autopsie de chaque trade fini, 24 h après (`autopsie.py`). Quatre cryptos ajoutées (SPX, ETC, TRUMP, MAGIC), non cochées.
- 27/12/2026, à la demande du propriétaire : plus aucun argent inventé (simulation, Trader, essai en direct). La grille avec le vote (`labo_grille.py`, 4 contrôles sur 4) remplace l'ancienne règle, directement en réel. L'accord donné pour l'ancienne règle ne vaut pas pour elle : elle est livrée éteinte et ne s'allume qu'avec le mot de passe.
- `tests/test_direct.py` fait tourner la grille en direct contre un faux Revolut X (pannes, réponses perdues, programme tué) et vérifie que les comptes tombent juste, et que le résultat est celui du Labo sur la même suite de prix. Aucun vrai ordre n'a encore été passé avec cette version.
- Limites connues : pas d'ordre stop chez Revolut X (la crypto est déjà réservée par les ventes en attente) ; sortie vérifiée toutes les 30 minutes environ ; un étage ne fait qu'une action par passage.
- 27/12/2026, à la demande du propriétaire : jauge en pourcentage à la place de l'échelle des étages (gardée dans « Voir le détail ») ; choix des cryptos de la grille dans Réglages ; grille PEPE en argent virtuel, seule exception à « plus d'argent inventé ».
- 27/12/2026, nombre de trades par jour, prix de 2018 à 2026, Bitcoin et Ether, avec le vote (gain au début, à la fin, pire baisse, ordres par jour ouvert) : ± 35 % / 4 % : +242 %, +58 %, 28 %, 1,6. ± 35 % / 2 % : +209 %, +53 %, 28 %, 5,7. ± 20 % / 2 % : +168 %, +64 %, 31 %, 5,7. ± 20 % / 1 % : +102 %, +44 %, 32 %, 19. ± 10 % / 1 % : -15 %, +17 %, 46 %, 19. ± 5 % / 0,5 % : -97 %, -53 %, 97 %, 54. Plus de trades, moins d'argent : on s'arrête à 6 par jour. Sans le vote, toutes ces grilles perdent sur les 365 derniers jours (de -26 % à -65 %).
- PEPE sans le vote, depuis 2023 : ± 35 % / 4 % : +64 % (baisse 74 %) ; ± 35 % / 2 % : +5 % (baisse 74 %), 6 ordres par jour ; plus serré, elle perd presque tout. L'essai virtuel joue ± 35 % / 2 %.
- 27/12/2026, idée du propriétaire : commencer juste après une grosse chute, sans attendre le vote. Règle écrite avant le résultat (30 % sous le plus haut de 60 jours, vote à 0 ou 1, sortie par le bas puis on attend le vote, 100 jours). Bitcoin et Ether, 377 départs sur une vingtaine de chutes, contre attendre : ± 35 % / 4 % : +3,1 % contre +1,8 % (avant 2022 : +3,7 contre +2,4 ; depuis 2022 : +2,1 contre +0,8), 66 % de gagnants, pire -37 % contre -17 %, 30 % de sorties par le bas : accepté. ± 20 % / 2 % : +0,5 % contre +0,2 %, 44 % de gagnants : refusé. ± 20 % / 1 % : -0,6 % : refusé. Bitcoin seul depuis 2022 : -3,2 % contre -1,2 %. Le seuil (20, 25 ou 30 %) change peu le résultat.
- 27/12/2026, à la demande du propriétaire : logos des cryptos (paquets libres, voir `logos/LICENCES.txt`), une carte par crypto, emojis dans les notifications, temps avant le prochain ordre. Ce temps est une durée, jamais une direction. Règle écrite avant le résultat, prix de 2018 à 2026 : sur la seconde moitié, « 1 chance sur 2 » tombe juste 52 fois sur 100, et « 8 chances sur 10 » 84 fois sur 100. Le gilet « RÉEL » de Pépite est retiré.
- 28/12/2026, à la demande du propriétaire : la grille virtuelle de PEPE est remplacée par son indicateur BUY / SELL (FVG + OTE, 15 minutes) avec un levier, toujours en argent virtuel. Rejoué avant la mise en ligne sur PEPE de mai 2023 à décembre 2026 (mise de 20 %, frais et écart compris) : environ 2 signaux par semaine, 38 % de gagnants. 100 € deviennent 78 € à ×2, 33 € à ×5, 10 € à ×10, 1 € à ×20. Il ne doit donc jamais passer en réel tel quel.
- 28/12/2026, demandé par le propriétaire : écran Scalper avec SuperTrend. BUY toujours à la main, jamais automatique ; Pepe virtuel (FVG + OTE + levier) remplacé par le même écran en argent virtuel. Test de SuperTrend sur 2 ans en 15 minutes, 5 grosses cryptos : 37 % de trades gagnants, −0,09 % par trade après 0,18 % de frais (achat et vente à découvert ; l'écran ne fait que l'achat).
- 29/12/2026, demandé par le propriétaire : mode Auto du Scalper (15 minutes, éteint au départ, allumé par mot de passe). Règle exacte rejouée ensuite sur 3 ans, SOL, XRP, BNB et LTC, hausse seulement, stop sur la ligne, frais et écart compris : 5 030 trades, 28 % de gagnants, −0,26 % par trade, −0,3 % par jour en moyenne (25 % de jours gagnants, 57 % perdants), −6 % (SOL) à −13 % (LTC) par mois. Le chiffre d'avant (37 %, −0,09 %) comptait aussi la vente à découvert et pas le stop. Le propriétaire a été prévenu.
