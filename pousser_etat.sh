#!/usr/bin/env bash
# Enregistre l'état chiffré sur la branche "etat" (un seul commit, remplacé à chaque fois).
set -euo pipefail
[ -f "$1" ] || exit 0
# Jamais autre chose que l'état chiffré : un fichier minuscule ou lisible ne doit pas l'écraser.
if [ "$(stat -c %s "$1")" -lt 2000 ] || [ "$(head -c 1 "$1")" = "{" ]; then
  echo "::error::Ce fichier n'est pas l'état du bot : rien n'est écrasé"
  exit 1
fi
blob=$(git hash-object -w "$1")
arbre=$(printf '100644 blob %s\tacti.enc\n' "$blob" | git mktree)
commit=$(git -c user.name=acti -c user.email=acti@users.noreply.github.com commit-tree "$arbre" -m "État chiffré")
git push --quiet --force origin "$commit:refs/heads/etat"
