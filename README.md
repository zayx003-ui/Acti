# ACTI : bot crypto, simulation et réel

Prix et ordres **Revolut X** uniquement. Le mode réel est éteint par défaut, plafonné à 50 € dans le code, et s'éteint tout seul après 100 jours. Aucun gain n'est garanti ; ce n'est pas un conseil en investissement.

- **Page** : https://zayx003-ui.github.io/Acti/ (mot de passe demandé)
- **Appli Android** : https://github.com/zayx003-ui/Acti/releases/download/appli/ACTI.apk
- **Secours sans la page** : onglet *Actions* > *Bot ACTI* > *Run workflow* > `urgence` (vend tout et éteint)

## Sécurité
| Secret GitHub | Rôle |
|---|---|
| `ACTI_MDP` | chiffre l'état, la page, les commandes et la signature de l'appli (AES-256) |
| `REVX_CLE` | clé API Revolut X |
| `REVX_PRIVEE` | clé privée Ed25519 qui signe les ordres |

Une commande n'est acceptée que chiffrée avec le mot de passe, une seule fois, pendant 30 minutes. Un achat est enregistré avant d'être envoyé, porte un identifiant unique et n'est jamais renvoyé à l'aveugle. Après chaque achat, un ordre stop + objectif est posé chez Revolut X puis relu ; s'il n'est pas confirmé, le bot revend.

## Fichiers
`strategie.py` règles · `controle.py` prix douteux · `garde.py` droit de veto avant tout achat · `memoire.py` chaque signal et sa suite · `labo.py` test des règles sur l'historique Revolut X (branche `labo`) · `labo_lent.py` règles lentes sur plusieurs années · `lent.py` leur essai en direct, argent inventé · `manuel.py` écran Trader, argent inventé · `poche.py` fin des anciens Mode actif et Mode lent (n'achète plus rien) · `labo_idees.py` nouvelles idées, sur plusieurs années · `labo_pertes.py` ce que les pertes apprennent · `autopsie.py` ce qui se passe après chaque vente · `backtest.py` test sur le passé · `compte.py` vie d'une position et courtiers · `prive.py` ordres signés · `revolutx.py` données publiques · `robot.py` un passage complet · `page.html` et `js/` la page (graphiques : Lightweight Charts de TradingView, licence Apache 2.0) · `android/` l'appli

`js/jeux.js` : les mini-jeux (points sans valeur). IA rapide facultative : la page appelle Groq avec la clé de la personne, chiffrée sur son téléphone ; sinon `ia.py` répond depuis GitHub.

Tests : `pip install cryptography && python -m unittest discover tests`
