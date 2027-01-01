#!/usr/bin/env bash
set -eu
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
test -e /dev/kvm
sudo chown "$(id -u)" /dev/kvm
sdkmanager 'system-images;android-34;google_apis;x86_64'
export ANDROID_USER_HOME="$RUNNER_TEMP/android"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
mkdir -p "$ANDROID_AVD_HOME"
echo no | avdmanager create avd --force --device pixel_3a -n qa --path "$ANDROID_AVD_HOME/qa.avd" -k 'system-images;android-34;google_apis;x86_64'
python3 QA/android_smoke.py &
server=$!
test -e "$ANDROID_AVD_HOME/qa.avd/config.ini"
printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-34\n' "$ANDROID_AVD_HOME/qa.avd" > "$ANDROID_AVD_HOME/qa.ini"
avdmanager list avd
emulator -list-avds
emulator -accel-check
adb start-server
emulator -avd qa -no-window -no-boot-anim -no-audio -gpu swiftshader -no-snapshot -cores 2 -memory 2048 -partition-size 2048 > /tmp/avd.txt 2>&1 &
pid=$!
for i in $(seq 1 36); do
  if ! kill -0 "$pid" 2>/dev/null; then
    tail -40 /tmp/avd.txt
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
  for i in $(seq 1 30); do
    if test -f "$2.seen"; then break; fi
    sleep 1
  done
  sleep 1
  adb exec-out screencap -p > "$1.png"
  test -f "$2.seen"
  echo "PASS $1"
}
launch
check launch home
test -f version.seen
echo 'PASS version'
# Pixel 3a portrait. This is the visible More target in the bottom bar.
adb shell input tap 950 2090
check navigation more
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
check rotation wide
mv home.seen "consumed-$RANDOM.seen"
adb shell input keyevent 4
check back home
adb shell am force-stop "$app"
kill "$server"
launch
adb exec-out screencap -p > offline.png
adb shell uiautomator dump /sdcard/window.xml
adb exec-out cat /sdcard/window.xml > offline.xml
grep -qi 'Retry' offline.xml
echo 'PASS offline'
python3 QA/android_smoke.py &
mv home.seen "consumed-$RANDOM.seen"
sleep 1
adb shell am force-stop "$app"
launch
check restart home
