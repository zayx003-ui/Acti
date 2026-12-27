#!/usr/bin/env bash
# Enregistre un fichier chiffré sur une branche (un seul commit, remplacé à chaque fois). Usage : pousser_etat.sh FICHIER [BRANCHE] [NOM]
set -euo pipefail
[ -f "$1" ] || exit 0
branche=${2:-etat} nom=${3:-acti.enc}
blob=$(git hash-object -w "$1")
arbre=$(printf '100644 blob %s\t%s\n' "$blob" "$nom" | git mktree)
commit=$(git -c user.name=acti -c user.email=acti@users.noreply.github.com commit-tree "$arbre" -m "État chiffré")
git push --quiet --force origin "$commit:refs/heads/$branche"
