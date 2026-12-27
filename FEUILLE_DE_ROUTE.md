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
4. **Simulation** pendant au moins trois mois, comparée au Labo.
5. **Interface.** Une page Intelligence, quatre onglets, peu de texte. Puis le guide.

## Une règle peut passer en réel si
- au moins 300 trades sur des données jamais utilisées pour la régler ;
- gain moyen après frais positif, même dans l'estimation basse à 95 % ;
- meilleure que 95 % des achats au hasard ;
- pire baisse sous 20 % ;
- simulation conforme au Labo ;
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
