#!/usr/bin/env bash
# Construit l'APK avec les outils Android seuls (sans Gradle). Usage : construire.sh SIGNATURE MOT_DE_PASSE_FICHIER NUMERO
set -euo pipefail
cd "$(dirname "$0")"
BT=$(ls -d "$ANDROID_HOME"/build-tools/3[45]* | sort -V | tail -1)
PLAT=$(ls -d "$ANDROID_HOME"/platforms/android-3[45]* | sort -V | tail -1)/android.jar
rm -rf sortie && mkdir -p sortie/classes sortie/gen
for f in ../logos/*.png; do cp "$f" "res/drawable-nodpi/lg_$(basename "$f")"; done  # les mêmes logos que la page
"$BT/aapt2" compile --dir res -o sortie/res.zip
"$BT/aapt2" link -I "$PLAT" --manifest AndroidManifest.xml --java sortie/gen --version-code "$3" --version-name "2.$3" -o sortie/brut.apk sortie/res.zip
javac -Xlint:-options -source 11 -target 11 -classpath "$PLAT" -d sortie/classes $(find src sortie/gen -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$PLAT" --output sortie $(find sortie/classes -name '*.class')
(cd sortie && zip -q brut.apk classes.dex)
"$BT/zipalign" -f 4 sortie/brut.apk sortie/aligne.apk
"$BT/apksigner" sign --ks "$1" --ks-pass "file:$2" --out sortie/ACTI.apk sortie/aligne.apk
"$BT/apksigner" verify --print-certs sortie/ACTI.apk | head -2
