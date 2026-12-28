#!/usr/bin/env bash
set -euo pipefail
mkdir -p sortie; A=fr.acti.alarme
adb install -r sortie/Alarme.apk; adb shell pm grant $A android.permission.POST_NOTIFICATIONS
adb logcat -c; adb shell am start -W -n $A/.Ecran; sleep 4
adb exec-out screencap -p > sortie/e1.png
toucher() { adb shell uiautomator dump /sdcard/u.xml > /dev/null; adb shell cat /sdcard/u.xml > /tmp/u.xml; python3 -c "
import re,sys
x=open('/tmp/u.xml').read(); m=re.search('text=\"'+sys.argv[1]+'\"[^>]*bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]',x); a=list(map(int,m.groups())); print((a[0]+a[2])//2,(a[1]+a[3])//2)" "$1" > /tmp/p; adb shell input tap $(cat /tmp/p); }
adb shell dumpsys deviceidle whitelist +$A > /dev/null
toucher "Allumer l'alarme" || toucher "Allumer l&#39;alarme"; sleep 100
adb exec-out screencap -p > sortie/e2.png
adb shell dumpsys notification --noredact > /tmp/n.txt; grep -E 'android.(title|text)=' /tmp/n.txt | grep -iE 'alarme|surveille|SELL|BUY' | head
grep -q 'Je surveille' /tmp/n.txt; echo "::notice::$(grep -oE 'Je surveille [^)]*' /tmp/n.txt | head -1)"
toucher "Essayer une notification"; sleep 2; adb exec-out screencap -p > sortie/e3.png
adb shell dumpsys notification --noredact | grep -q '🔴 SELL Bitcoin'
adb shell input swipe 500 1500 500 400; sleep 1; adb exec-out screencap -p > sortie/e4.png
adb shell input keyevent 26; sleep 130
adb shell dumpsys activity services $A | grep -q 'isForeground=true'
adb logcat -d > /tmp/log.txt; if grep -E "FATAL EXCEPTION|ANR in $A" -A12 /tmp/log.txt; then exit 1; fi
adb shell am start-foreground-service -n $A/.Garde -a arret > /dev/null 2>&1 || true
echo "::notice::Appli essayée : s'allume, surveille, prévient, tient écran éteint"
