#!/usr/bin/env bash
set -eu
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
test -e /dev/kvm
sudo chown "$(id -u)" /dev/kvm
sdkmanager 'system-images;android-34;google_apis;x86_64'
echo no | avdmanager create avd --force --device pixel_3a -n qa -k 'system-images;android-34;google_apis;x86_64'
python3 QA/android_smoke.py &
server=$!
df -h "$HOME"
emulator -list-avds
emulator -accel-check
adb start-server
emulator -avd qa -no-window -no-boot-anim -no-audio -gpu swiftshader -no-snapshot -cores 2 -memory 2048 -partition-size 2048 > /tmp/avd.txt 2>&1 &
pid=$!
for i in $(seq 1 36); do
  if ! kill -0 "$pid" 2>/dev/null; then
    tail -40 /tmp/avd.txt
    if grep -qi 'disk space' /tmp/avd.txt; then
      echo 'Use smaller emulator data partition on this ephemeral runner'
      sed -i 's/^disk.dataPartition.size.*/disk.dataPartition.size=1600M/' "$HOME/.android/avd/qa.avd/config.ini"
      emulator -avd qa -no-window -no-boot-anim -no-audio -gpu swiftshader -no-snapshot -cores 2 -memory 2048 > /tmp/avd.txt 2>&1 &
      break
    fi
    exit 1
  fi
  if adb devices | grep -q emulator; then break; fi
  sleep 2
done
trap 'adb emu kill || true' EXIT
timeout 120 adb wait-for-device || { tail -40 /tmp/avd.txt; exit 1; }
for i in $(seq 1 60); do
  if [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]; then break; fi
  sleep 3
done
adb shell input keyevent 82
adb reverse tcp:18786 tcp:18786
adb install CreaseGlobal-1.0.0-qa.apk
app=com.creaseglobal.cricket.qa
launch(){ adb shell am start -W -n "$app/com.creaseglobal.cricket.Centre"; sleep 4; }
check(){
  adb exec-out screencap -p > "$1.png"
  adb shell uiautomator dump /sdcard/window.xml
  adb exec-out cat /sdcard/window.xml > "$1.xml"
  grep -qi "$2" "$1.xml" || { head -c 1400 "$1.xml"; exit 1; }
  echo "PASS $1"
}
launch
check launch 'Match centre'
python3 - <<'PY'
import xml.etree.ElementTree as ET, subprocess,re
for el in ET.parse('launch.xml').iter():
    if el.get('text','').lower()=='more' or el.get('content-desc','').lower()=='more':
        x,y,a,b=map(int,re.findall(r'\d+',el.get('bounds')))
        subprocess.run(['adb','shell','input','tap',str((x+a)//2),str((y+b)//2)],check=True)
        break
else: raise RuntimeError('More not accessible')
PY
sleep 2
check navigation 'Browse series'
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
sleep 3
check rotation 'Browse series'
adb shell input keyevent 4
sleep 2
check back 'Match centre'
adb shell am force-stop "$app"
kill "$server"
launch
check offline 'Retry'
python3 QA/android_smoke.py &
sleep 1
adb shell am force-stop "$app"
launch
check restart 'Match centre'
