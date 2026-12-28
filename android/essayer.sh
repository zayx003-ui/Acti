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
# Suivi en direct : faux ordres (un déjà dépassé, un très loin), vrais prix de Kraken, aucun code GitHub.
if adb root > /dev/null 2>&1; then
  sleep 5; adb wait-for-device
  adb shell am force-stop fr.acti.bot
  cat > /tmp/acti.xml <<'XML'
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="direct" value="true" />
    <long name="widget_t" value="1" />
    <string name="widget">{&quot;silence&quot;:false,&quot;somme&quot;:5,&quot;reste&quot;:0,&quot;frais&quot;:0.09,&quot;guet&quot;:[{&quot;k&quot;:&quot;BTC&quot;,&quot;n&quot;:&quot;Bitcoin&quot;,&quot;d&quot;:40000,&quot;b&quot;:1,&quot;h&quot;:90000,&quot;s&quot;:0.005,&quot;q&quot;:0,&quot;e&quot;:2.55,&quot;o&quot;:[[&quot;v&quot;,2],[&quot;a&quot;,1]]},{&quot;k&quot;:&quot;ETH&quot;,&quot;n&quot;:&quot;Ether&quot;,&quot;d&quot;:1000,&quot;b&quot;:900,&quot;h&quot;:3000,&quot;s&quot;:0.006,&quot;q&quot;:0,&quot;e&quot;:2.55,&quot;o&quot;:[[&quot;a&quot;,1]]}]}</string>
</map>
XML
  adb push /tmp/acti.xml /data/data/fr.acti.bot/shared_prefs/acti.xml > /dev/null
  qui=$(adb shell stat -c %u /data/data/fr.acti.bot | tr -d '\r')
  adb shell chown "$qui:$qui" /data/data/fr.acti.bot/shared_prefs/acti.xml
  adb shell restorecon /data/data/fr.acti.bot/shared_prefs/acti.xml
  adb logcat -c
  adb shell am start -W -n fr.acti.bot/.Principale > /dev/null
  sleep 25
  adb shell dumpsys activity services fr.acti.bot | grep -q 'isForeground=true'
  adb shell dumpsys notification --noredact > /tmp/notifs.txt
  grep -q 'Bitcoin est monté à 2,00' /tmp/notifs.txt
  if grep -q 'Ether est' /tmp/notifs.txt; then echo "alerte de trop"; exit 1; fi
  grep -q 'Ta grille : +2,0' /tmp/notifs.txt
  grep -E 'android.(title|text|bigText)=' /tmp/notifs.txt | grep -E 'grille|Bitcoin|Ether' | sort -u | head -8
  adb shell cmd statusbar expand-notifications; sleep 12
  adb exec-out screencap -p > android/sortie/notif1.png || true
  # déplier la notification fixe
  adb shell uiautomator dump /sdcard/u.xml > /dev/null 2>&1 || true
  python3 - "$(adb shell cat /sdcard/u.xml)" > "$RUNNER_TEMP/tap" <<'PY' || true
import re, sys
x = sys.argv[1]; k = x.find("Ta grille")
m = re.search(r'expand_button[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x[k:]) or re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x[k:])
a, b, c, d = map(int, m.groups()); print((a + c) // 2, (b + d) // 2)
PY
  echo "toucher : $(cat "$RUNNER_TEMP/tap")"; adb shell input tap $(cat "$RUNNER_TEMP/tap") || true; sleep 3
  adb exec-out screencap -p > android/sortie/notif2.png || true
  adb shell cmd statusbar collapse; sleep 1
  # Écran éteint, sur batterie, puis sommeil profond : le téléphone doit pouvoir dormir, et l'alarme doit continuer à faire regarder les prix.
  adb shell dumpsys power | grep -q "PARTIAL_WAKE_LOCK.*'acti:suivi'" || { echo "::error::Branché, le suivi devrait rester vigilant"; exit 1; }
  adb shell dumpsys battery unplug; adb shell input keyevent 26; sleep 75
  adb shell dumpsys deviceidle force-idle deep || true; adb logcat -c; libre=0
  for i in $(seq 40); do sleep 5; adb shell dumpsys power | grep -q "PARTIAL_WAKE_LOCK.*'acti:suivi'" || libre=$((libre + 1)); done
  regards=$(adb logcat -d -s ActiSuivi | grep -c 'regard grille' || true)
  echo "écran éteint : téléphone libre de dormir $libre fois sur 40, regards en 3 min 30 : $regards"
  adb shell dumpsys alarm | grep -m3 'Suivi\$Reveil' || true; adb shell dumpsys deviceidle get deep
  [ "$libre" -ge 32 ] && [ "$regards" -ge 2 ] && [ "$regards" -le 4 ] || { echo "::error::Économie de batterie : $libre/40, $regards regards"; adb logcat -d -s ActiSuivi; exit 1; }
  adb logcat -c; adb shell dumpsys deviceidle unforce; adb shell input keyevent KEYCODE_WAKEUP; sleep 6
  adb logcat -d -s ActiSuivi | grep -q 'regard grille' || { echo "::error::Écran rallumé : prix pas relus"; exit 1; }
  adb shell dumpsys battery reset; echo "::notice::Économie de batterie : dort entre deux regards, même en sommeil profond, et relit les prix quand l'écran se rallume"
  adb shell dumpsys activity services fr.acti.bot | grep -q 'isForeground=true'
  adb exec-out screencap -p > android/sortie/suivi.png || true
  adb shell am start-foreground-service -n fr.acti.bot/.Suivi -a arret > /dev/null
  sleep 4
  if adb shell dumpsys activity services fr.acti.bot | grep -q 'isForeground=true'; then echo "le suivi ne s'arrête pas"; exit 1; fi
  adb logcat -d > /tmp/log2.txt
  if grep -E "FATAL EXCEPTION|ANR in fr.acti" -A12 /tmp/log2.txt; then exit 1; fi
  echo "::notice::Suivi en direct : alerte reçue, continue écran éteint, s'arrête sur demande"
else
  echo "::warning::Suivi en direct non essayé (émulateur sans accès complet)"
fi
# Scalping : la page demande de surveiller Solana et Pepe. Vrais prix de Kraken, puis une notification d'essai.
if adb root > /dev/null 2>&1; then
  sleep 3; adb wait-for-device; adb shell am force-stop fr.acti.bot
  printf '%s' '<?xml version="1.0" encoding="utf-8" standalone="yes" ?><map><string name="scalp">[{&quot;k&quot;:&quot;SOL&quot;,&quot;n&quot;:&quot;Solana&quot;,&quot;m&quot;:15,&quot;v&quot;:false},{&quot;k&quot;:&quot;PEPE&quot;,&quot;n&quot;:&quot;Pepe&quot;,&quot;m&quot;:5,&quot;v&quot;:true}]</string></map>' > /tmp/acti.xml
  adb push /tmp/acti.xml /data/data/fr.acti.bot/shared_prefs/acti.xml > /dev/null
  qui=$(adb shell stat -c %u /data/data/fr.acti.bot | tr -d '\r'); adb shell chown "$qui:$qui" /data/data/fr.acti.bot/shared_prefs/acti.xml; adb shell restorecon /data/data/fr.acti.bot/shared_prefs/acti.xml
  adb logcat -c; adb shell input keyevent KEYCODE_WAKEUP; adb shell wm dismiss-keyguard; sleep 2; adb shell am start -W -n fr.acti.bot/.Principale > /dev/null
  bon=non
  for i in $(seq 18); do
    sleep 6; adb shell dumpsys notification --noredact > /tmp/notifs.txt; adb shell cat /data/data/fr.acti.bot/shared_prefs/acti.xml > /tmp/apres.xml || true
    if grep -q 'Je te préviens quand SuperTrend passe en BUY : Solana et Pepe' /tmp/notifs.txt && grep -q 'scalp_vu_SOL15' /tmp/apres.xml && grep -q 'scalp_vu_PEPE5' /tmp/apres.xml; then bon=oui; echo "scalping prêt après $((i * 6)) s"; break; fi
  done
  if [ "$bon" = non ]; then cat /tmp/apres.xml; grep -E 'android.(title|text)=' /tmp/notifs.txt | sort -u; adb logcat -d | grep -iE 'acti|ForegroundService' | tail -40; echo "::error::Scalping : rien n'est surveillé"; exit 1; fi
  adb shell am start-foreground-service -n fr.acti.bot/.Suivi -a essai > /dev/null; sleep 3
  adb shell dumpsys notification --noredact | grep -q 'BUY Solana (essai'
  adb exec-out screencap -p > android/sortie/scalp.png || true
  adb logcat -d > /tmp/log3.txt; if grep -E "FATAL EXCEPTION|ANR in fr.acti" -A12 /tmp/log3.txt; then exit 1; fi
  echo "::notice::Scalping : SuperTrend lu sur les vrais prix, notification BUY affichée"
fi
n=$(adb shell dumpsys appwidget | grep -c 'fr.acti.bot/fr.acti.bot.Widget' || true)
[ "$n" -ge 3 ]
echo "::notice::Widgets reconnus par Android : $n"
echo "::notice::L'appli s'installe, s'ouvre et reste ouverte"
