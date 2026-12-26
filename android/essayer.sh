#!/usr/bin/env bash
# Installe l'appli, l'ouvre, force une vérification des notifications et contrôle qu'elle ne plante pas.
set -euo pipefail
adb install -r android/sortie/ACTI.apk
adb shell pm grant fr.acti.bot android.permission.POST_NOTIFICATIONS
adb logcat -c
adb shell am start -W -n fr.acti.bot/.Principale
sleep 25
adb shell am start -W -a android.intent.action.VIEW -d "acti://ecran/Solde" -n fr.acti.bot/.Principale
sleep 3
adb exec-out screencap -p > android/sortie/ecran.png
adb shell cmd jobscheduler run -f fr.acti.bot 1
sleep 8
adb logcat -d > /tmp/log.txt
if grep -E "FATAL EXCEPTION|ANR in fr.acti" /tmp/log.txt; then exit 1; fi
adb shell pidof fr.acti.bot > /dev/null
n=$(adb shell dumpsys appwidget | grep -c 'fr.acti.bot/fr.acti.bot.Widget' || true)
[ "$n" -ge 2 ]
echo "::notice::Widgets reconnus par Android : $n"
echo "::notice::L'appli s'installe, s'ouvre et reste ouverte"
