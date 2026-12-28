# ACTI : une grille crypto

Prix et ordres **Revolut X** uniquement, en vrai argent. La grille est éteinte tant que son propriétaire ne l'allume pas avec son mot de passe, plafonnée à 50 € dans le code, et s'éteint toute seule après 100 jours. Aucun gain n'est garanti ; ce n'est pas un conseil en investissement.

**La règle** : une zone de ± 35 % autour du prix, 18 étages de 4 %. Chaque étage achète à son prix et revend un étage plus haut, avec des ordres qui attendent chez Revolut X. Une fois par jour, trois moyennes (50, 100, 200 jours) votent : au moins deux oui pour ouvrir, sinon tout est annulé et vendu.

**Trades par jour** : deux rythmes au choix, mesurés de 2018 à 2026 sur Bitcoin et Ether avec le vote. Environ 2 ordres par jour ouvert (± 35 %, étages de 4 %, pire baisse 28 %) ou environ 6 (± 20 %, étages de 2 %, pire baisse 31 %).

**Commencer sans attendre** : au choix à l'allumage, au rythme calme seulement, pour une crypto tombée d'au moins 30 % en 60 jours. Si elle sort par le bas, ou dès que le vote dit oui, le vote reprend la main.

**À l'écran** : une jauge par crypto, en pourcentage du prix de départ, avec ce qu'il faut de hausse pour vendre et de baisse pour acheter. Le prix à l'écran vient de Kraken, toutes les 10 secondes, car Revolut X n'autorise pas une page web à lire les siens ; le bot, lui, n'utilise que Revolut X.

**Scalper** : l'indicateur SuperTrend (10, 3) dit BUY ou SELL sur Solana, XRP, BNB ou Litecoin (Bitcoin et Ether aussi, quand la grille ne les utilise pas), en bougies de 5, 15 ou 30 minutes . C'est la personne qui appuie sur BUY et choisit la somme (`scalp.py`). Le bot revérifie sur les prix de Revolut X, achète, puis pose un stop sur la ligne verte ; le stop monte avec elle. Il vend si SuperTrend passe en SELL. L'argent de la grille est réservé. PEPE y est en argent virtuel, seulement dans la page (`js/scalp.js`). Le téléphone prévient quelques secondes après la bougie qui passe en BUY.

- **Page** : https://zayx003-ui.github.io/Acti/ (mot de passe demandé)
- **Appli Android** : https://github.com/zayx003-ui/Acti/releases/download/appli/ACTI.apk
- **Secours sans la page** : onglet *Actions* > *Bot ACTI* > *Run workflow* > `urgence` (annule tout, vend tout et éteint)

**Ouverture** : l'appli est gardée sur le téléphone (`sw.js`), avec la dernière copie chiffrée des chiffres. Elle s'ouvre tout de suite, même si GitHub est en panne, et se met à jour en entier ou pas du tout.

**Notifications en direct** (appli Android, au choix) : le téléphone compare le prix public de Kraken aux ordres de la grille, prévient dès qu'un ordre est touché, puis lance un passage du bot, qui confirme. L'appli n'a aucune clé Revolut X : elle ne peut ni acheter ni vendre.

## Sécurité
| Secret GitHub | Rôle |
|---|---|
| `ACTI_MDP` | chiffre l'état, la page, les commandes et la signature de l'appli (AES-256) |
| `REVX_CLE` | clé API Revolut X |
| `REVX_PRIVEE` | clé privée Ed25519 qui signe les ordres |

Une commande n'est acceptée que chiffrée avec le mot de passe, une seule fois, pendant 30 minutes. Un achat est enregistré avant d'être envoyé, porte un identifiant unique et n'est jamais renvoyé à l'aveugle. La grille n'a pas d'ordre stop chez Revolut X : la sortie par le bas, le vote et la perte totale sont vérifiés à chaque passage du bot, toutes les 30 minutes environ.

## Fichiers
`grille.py` la grille en direct : ouvrir, relever, remettre les ordres, fermer · `garde.py` droit de veto avant d'ouvrir · `compte.py` courtier Revolut X, et fin de vie des positions de l'ancienne règle · `poche.py` fin des anciens Mode actif et Mode lent · `prive.py` ordres signés · `revolutx.py` données publiques · `robot.py` un passage complet · `strategie.py` tendance et note sur 100 (information seulement) · `controle.py` prix douteux · `labo_grille.py` la grille sur plusieurs années de prix · `labo.py`, `labo_lent.py`, `labo_idees.py`, `labo_pertes.py`, `backtest.py` les autres tests sur le passé (branche `labo`) · `page.html` et `js/` la page (graphiques : Lightweight Charts de TradingView, licence Apache 2.0 ; police IBM Plex Sans, licence OFL) · `android/` l'appli

`js/jeux.js` : les mini-jeux (points sans valeur). IA rapide facultative : la page appelle Groq avec la clé de la personne, chiffrée sur son téléphone ; sinon `ia.py` répond depuis GitHub.

Tests : `pip install cryptography && python -m unittest discover tests`
