#!/usr/bin/env bash
# No changes to the phone app, no external app launches, no network permission.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK required}}"
bt="${BUILD_TOOLS:-$sdk/build-tools/35.0.0}"
adb="$sdk/platform-tools/adb"
jar="$sdk/platforms/android-35/android.jar"
serial="${ANDROID_SERIAL:?Set ANDROID_SERIAL to a test emulator}"
[[ "$serial" == emulator-* && "$("$adb" -s "$serial" shell getprop ro.kernel.qemu | tr -d '\r')" == 1 ]]
tmp=$(mktemp -d)
installed=0
cleanup() {
  if ((installed));then "$adb" -s "$serial" uninstall io.meshctx.phone.checks >/dev/null || true;fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
"$bt/aapt2" link -o "$tmp/test.apk" -I "$jar" --manifest tests/AndroidManifest.xml
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$jar:$bt/core-lambda-stubs.jar" -d "$tmp/classes" \
    src/io/meshctx/phone/{Actions,Link,SelectedPhoto}.java tests/IntentChecks.java
jar cf "$tmp/checks.jar" -C "$tmp/classes" .
"$bt/d8" --lib "$jar" --min-api 26 --output "$tmp" "$tmp/checks.jar"
(cd "$tmp";zip -q test.apk classes*.dex)
"$bt/zipalign" -f 4 "$tmp/test.apk" "$tmp/aligned.apk"
keytool -genkeypair -keystore "$tmp/checks.jks" -storepass android -keypass android -alias checks \
    -keyalg RSA -keysize 2048 -validity 1 -dname "CN=MeshCtx Instrumentation Test" -noprompt
"$bt/apksigner" sign --ks "$tmp/checks.jks" --ks-pass pass:android --out "$tmp/ready.apk" "$tmp/aligned.apk"
"$adb" -s "$serial" install --no-incremental "$tmp/ready.apk"
installed=1
"$adb" -s "$serial" shell am instrument -w io.meshctx.phone.checks/io.meshctx.phone.IntentChecks | tee "$tmp/result"
grep -q 'PHONE_CHECKS_OK' "$tmp/result"
