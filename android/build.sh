#!/usr/bin/env bash
# Builds and tests the Android app, and puts it where the phone page offers it (https://<this PC>:47801, "Get the app").
# Needs a JDK 21, Gradle 9.9 and the Android SDK; by default under %LOCALAPPDATA%\Android (jdk, gradle, Sdk).
# It is signed with ~/.config/martin/android-key.jks. Keep that file: an update signed with another key doesn't install.
set -e
cd "$(dirname "$0")"
A="${ANDROID_TOOLS:-$LOCALAPPDATA/Android}"
export JAVA_HOME="${JAVA_HOME:-$(cygpath -w "$A/jdk")}" ANDROID_HOME="${ANDROID_HOME:-$(cygpath -w "$A/Sdk")}"
[ -f "$HOME/.config/martin/android-key.properties" ] || { echo "There is no key to sign with: ~/.config/martin/android-key.properties"; exit 1; }
# With the real phone server beside it, so that LinkTest runs too.
PY="${LOCALAPPDATA:-}/martin/venv/Scripts/python.exe"; [ -x "$PY" ] || PY=python
PYTHONUTF8=1 "$PY" ../tests/android_link.py "$(cygpath -m "$A/gradle/bin/gradle.bat")" --console=plain -q :app:testDebugUnitTest --rerun :app:assembleRelease
# Shrinking once took away what the code scanner needs to start, which no test on this computer notices.
if awk '/^[^ ]/{of=/Registrar:?$/} of&&/void <init>\(\)/{found=1} END{exit !found}' app/build/outputs/mapping/release/usage.txt; then
  echo "The scanner's parts can't be made in this build: see app/proguard-rules.pro"; exit 1
fi
mkdir -p "$HOME/.local/share/martin"
cp app/build/outputs/apk/release/app-release.apk "$HOME/.local/share/martin/martin.apk"
ls -l "$HOME/.local/share/martin/martin.apk"
