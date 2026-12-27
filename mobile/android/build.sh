#!/usr/bin/env bash
# Independent, dependency-pinned debug build. Nothing is uploaded.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK required}}"
bt="${BUILD_TOOLS:-$sdk/build-tools/35.0.0}"
jar="$sdk/platforms/android-35/android.jar"
out="${OUT:-$PWD/build}"
mkdir -p "$out"
tmp=$(mktemp -d "$out/build.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
zxing="${ZXING_JAR:-$out/core-3.5.3.jar}"
if [[ ! -f "$zxing" ]]; then
  curl -fsSL https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.3/core-3.5.3.jar -o "$zxing"
fi
python3 - "$zxing" "$tmp/assets" <<'PY'
from pathlib import Path
import hashlib,json,sys
if hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()!='8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82':
    raise SystemExit("ZXing checksum mismatch")
a=Path(sys.argv[2])
a.mkdir()
labels=json.loads(Path('../../src/i18n_translations.json').read_text(encoding="utf-8"))
words={loc:{k[6:]:v for k,v in lang.items() if k.startswith('phone_')} for loc,lang in labels.items()}
assert len(words)==12 and all(x.keys()==words['zh'].keys() for x in words.values())
(a/'words.json').write_text(json.dumps(words,ensure_ascii=False),encoding="utf-8")
PY
cp NOTICE "$tmp/assets/NOTICE.txt"
"$bt/aapt2" compile --dir res -o "$tmp/res.zip"
"$bt/aapt2" link --java "$tmp/generated" -o "$tmp/app.apk" -I "$jar" -A "$tmp/assets" --manifest AndroidManifest.xml "$tmp/res.zip"
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$jar:$bt/core-lambda-stubs.jar" -classpath "$zxing" -d "$tmp/classes" "$tmp/generated/io/meshctx/phone/R.java" src/io/meshctx/phone/*.java
jar cf "$tmp/app.jar" -C "$tmp/classes" .
"$bt/d8" --lib "$jar" --min-api 26 --output "$tmp" "$tmp/app.jar" "$zxing"
(cd "$tmp";zip -q app.apk classes*.dex)
"$bt/zipalign" -f -p 4 "$tmp/app.apk" "$tmp/aligned.apk"
ks="${KEYSTORE:-$out/preview.jks}"
if [[ ! -f "$ks" ]];then
  keytool -genkeypair -keystore "$ks" -storepass android -keypass android -alias androiddebugkey \
    -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=MeshCtx Android Preview" -noprompt
fi
"$bt/apksigner" sign --ks "$ks" --ks-pass pass:android --out "$out/MeshCtx-Phone-preview.apk" "$tmp/aligned.apk"
"$bt/apksigner" verify --verbose "$out/MeshCtx-Phone-preview.apk"
