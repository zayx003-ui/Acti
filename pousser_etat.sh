#!/usr/bin/env bash
# Enregistre l'état chiffré sur la branche "etat" (un seul commit, remplacé à chaque fois).
set -euo pipefail
[ -f "$1" ] || exit 0
blob=$(git hash-object -w "$1")
arbre=$(printf '100644 blob %s\tacti.enc\n' "$blob" | git mktree)
commit=$(git -c user.name=acti -c user.email=acti@users.noreply.github.com commit-tree "$arbre" -m "État chiffré")
git push --quiet --force origin "$commit:refs/heads/etat"
