#!/bin/sh
# Builds build/app/smac-viewer.apk offline with the installed SDK. See README.md, "App Android".
set -eu
cd "$(dirname "$0")/.."

sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}
tools=${ANDROID_BUILD_TOOLS:-$(ls -d "$sdk"/build-tools/* | sort -V | tail -n 1)}
jar=${ANDROID_JAR:-$(ls -d "$sdk"/platforms/android-* | sort -V | tail -n 1)/android.jar}
for file in build/android/load build/gen/guest.bin "$jar" \
  "$tools/aapt" "$tools/d8" "$tools/zipalign" "$tools/apksigner"; do
  if [ ! -e "$file" ]; then
    echo "error: missing $file" >&2
    exit 1
  fi
done

keystore=${ANDROID_DEBUG_KEYSTORE:-$HOME/.android/debug.keystore}
if [ ! -f "$keystore" ]; then
  keystore=build/debug.keystore
  if [ ! -f "$keystore" ]; then
    keytool -genkeypair -keystore "$keystore" -storepass android -keypass android \
      -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 \
      -dname "CN=Android Debug,O=Android,C=US"
  fi
fi

out=build/app
rm -rf "$out"
mkdir -p "$out/assets/viewer" "$out/classes" "$out/dex/lib/arm64-v8a"
cp viewer/index.html viewer/grid.js "$out/assets/viewer/"
cp build/gen/guest.bin "$out/assets/"
cp build/android/load "$out/dex/lib/arm64-v8a/libsmacload.so"

javac --release 11 -classpath "$jar" -d "$out/classes" app/src/smac/viewer/MainActivity.java
"$tools/d8" --release --min-api 29 --lib "$jar" --output "$out/dex" \
  "$out"/classes/smac/viewer/*.class
"$tools/aapt" package -f -M app/AndroidManifest.xml -I "$jar" -A "$out/assets" \
  -F "$out/unaligned.apk"
aapt=$(cd "$tools" && pwd)/aapt
(cd "$out/dex" && "$aapt" add ../unaligned.apk classes.dex lib/arm64-v8a/libsmacload.so)
"$tools/zipalign" -f -p 4 "$out/unaligned.apk" "$out/aligned.apk"
"$tools/apksigner" sign --ks "$keystore" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias androiddebugkey --out "$out/smac-viewer.apk" "$out/aligned.apk"
echo "$out/smac-viewer.apk"
