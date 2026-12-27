#!/usr/bin/env bash
# Donne les chiffres (chiffrés) à la page par la branche "direct", sans attendre la publication. Ne touche jamais à la branche "etat".
set -euo pipefail
[ -f "$1" ] || exit 0
blob=$(git hash-object -w "$1")
arbre=$(printf '100644 blob %s\tdonnees.json\n' "$blob" | git mktree)
commit=$(git -c user.name=acti -c user.email=acti@users.noreply.github.com commit-tree "$arbre" -m "Chiffres du moment")
git push --quiet --force origin "$commit:refs/heads/direct"
