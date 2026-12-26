# ACTI : bot crypto en simulation

Vrais prix publics de Revolut X, **argent virtuel**. Aucun ordre réel, aucune clé Revolut. Ce n'est pas un conseil en investissement.

- **Voir le bot** : https://zayx003-ui.github.io/Acti/ (mot de passe demandé)
- **Le commander** : onglet *Actions* > *Bot ACTI* > *Run workflow*, puis choisir `pause`, `reprendre`, `urgence`, `vendre` ou `test`. Seul le propriétaire du dépôt peut le faire.

## Sécurité
Le code est public, les données non : l'état du bot et la page sont chiffrés (AES-256-GCM, clé dérivée du mot de passe par PBKDF2). Le mot de passe est dans le secret GitHub `ACTI_MDP`. S'il est perdu ou changé, l'ancien état est illisible : supprimer la branche `etat` pour repartir de zéro.

## Fonctionnement
Un passage environ toutes les 15 minutes, parfois en retard selon GitHub. Entre deux passages, le stop n'est pas surveillé en direct : le bot relit ensuite les bougies d'une minute manquées.

Tests : `pip install cryptography && python -m unittest discover tests`
